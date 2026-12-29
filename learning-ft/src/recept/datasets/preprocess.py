from typing import Any
from recept.datasets.schema import Conversation
from recept.tools import wire


def visible(c: Conversation) -> list[dict[str, str]]:
    chat = []
    for m in c.messages:
        role, text = m.role, m.content
        if role == "system":
            spec = {
                name: {k: v["type"] for k, v in schema["properties"].items()}
                for name, schema in c.available_tools.items()
            }
            text += " Required arguments " + wire(spec)
        elif role == "tool":
            role = "user"
            text = "OBSERVATION " + text
        elif role == "user":
            text = "CALLER " + text
        if "<|" in text:
            raise ValueError("reserved marker")
        chat.append(dict(role=role, content=text))
    return chat


def encode(tok: Any, c: Conversation, pad: int = 0) -> dict[str, list[int]]:
    chat = visible(c)
    rendered = tok.apply_chat_template(
        chat, tokenize=False, add_generation_prompt=False
    )
    ids = tok.encode(rendered, add_special_tokens=False)
    labels = [-100] * len(ids)
    cursor = 0
    end = tok.eos_token_id
    # This revision uses one atomic im_start and im_end per message.
    for message in chat:
        header = tok.encode(
            "<|im_start|>" + message["role"] + "\n", add_special_tokens=False
        )
        start = cursor + len(header)
        if ids[cursor:start] != header:
            raise ValueError("header drift")
        stop = ids.index(end, start)
        if tok.decode(ids[start:stop]) != message["content"]:
            raise ValueError("span mismatch")
        if message["role"] == "assistant":
            labels[start : stop + 1] = ids[start : stop + 1]
        if ids[stop + 1 : stop + 2] != [198]:
            raise ValueError("separator drift")
        cursor = stop + 2
    if cursor != len(ids) or not any(x != -100 for x in labels):
        raise ValueError("invalid supervision")
    if pad and pad < len(ids):
        raise ValueError("no truncation")
    extra = max(0, pad - len(ids))
    return dict(
        input_ids=ids + [tok.pad_token_id] * extra,
        attention_mask=[1] * len(ids) + [0] * extra,
        labels=labels + [-100] * extra,
    )
