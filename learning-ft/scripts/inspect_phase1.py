import json
from importlib.metadata import version
import unicodedata
import sys
from typing import Any

import torch
from recept.hardware import inspect
from recept.inference import Engine, format_chat
from recept.models import PRIMARY, REPORT, SPEC, tokenizer


def save(name: str, data: Any) -> None:
    (REPORT / f"{name}.json").write_text(
        json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    )


def tokens() -> None:
    t = tokenizer()
    examples = {
        "english": "Book an appointment tomorrow.",
        "hindi": "कल अपॉइंटमेंट बुक करें।",
        "roman": "Kal appointment book karein.",
        "mixed": "कल appointment book kar do.",
        "names": "Ananya Iyer, Aarav Shah",
        "date": "2027-01-05",
        "time": "09:30 IST",
        "fictional_phone": "+1 202-555-0142",
        "terms": "reschedule, availability, cancellation",
        "json": '{"name":"lookup","arguments":{"date":"2027-01-05"}}',
        "unicode": "Cafe\u0301",
        "nfc": "Café",
    }
    messages = [
        {"role": "system", "content": "You are a receptionist."},
        {"role": "user", "content": "Is Tuesday free?"},
    ]
    tools = [
        {
            "type": "function",
            "function": {
                "name": "lookup",
                "description": "Check availability",
                "parameters": {
                    "type": "object",
                    "properties": {"day": {"type": "string"}},
                    "required": ["day"],
                },
            },
        }
    ]
    examples.update(
        raw=messages[-1]["content"],
        chat=format_chat(t, messages),
        multi=format_chat(
            t,
            messages
            + [
                {"role": "assistant", "content": "What time?"},
                {"role": "user", "content": "At noon."},
            ],
        ),
        tool=format_chat(t, messages, tools),
    )
    records = {}
    for k, s in examples.items():
        b = t(s, add_special_tokens=False)
        ids = b.input_ids
        records[k] = dict(
            original=s,
            nfc=unicodedata.normalize("NFC", s),
            tokens=t.convert_ids_to_tokens(ids),
            ids=ids,
            count=len(ids),
            decoded=t.decode(ids),
            special_ids=[i for i in ids if i in t.all_special_ids],
            mask=b.attention_mask,
        )
    save(
        "tokenizer_inspection",
        dict(
            revision=SPEC.tokenizer_revision,
            bos=t.bos_token_id,
            eos=t.eos_token_id,
            pad=t.pad_token_id,
            special=dict(zip(t.all_special_tokens, t.all_special_ids, strict=True)),
            examples=records,
        ),
    )


@torch.inference_mode()
def architecture() -> None:
    e = Engine()
    m = e.model
    c = m.config
    groups = [["q_proj", "v_proj"], ["q_proj", "v_proj", "k_proj", "o_proj"]]
    groups.append(groups[-1] + ["up_proj", "down_proj", "gate_proj"])
    shapes = {
        k: [v.in_features, v.out_features]
        for k, v in m.named_modules()
        if k.split(".")[-1] in groups[-1]
    }
    assert len(shapes) == 7 * c.num_hidden_layers
    counts = {
        ",".join(g): {
            r: sum(r * sum(s) for k, s in shapes.items() if k.split(".")[-1] in g)
            for r in (4, 8, 16, 32)
        }
        for g in groups
    }
    train = sum(p.numel() for p in m.parameters() if p.requires_grad)
    save(
        "model_architecture",
        dict(
            model=PRIMARY,
            revision=SPEC.revision,
            architecture=type(m).__name__,
            load_s=e.load_s,
            parameters=m.num_parameters(),
            trainable=train,
            frozen=m.num_parameters() - train,
            layers=c.num_hidden_layers,
            hidden=c.hidden_size,
            intermediate=c.intermediate_size,
            heads=c.num_attention_heads,
            kv_heads=c.num_key_value_heads,
            vocab=c.vocab_size,
            embedding=list(m.get_input_embeddings().weight.shape),
            tied=m.get_input_embeddings().weight is m.get_output_embeddings().weight,
            device=e.device,
            dtype=e.dtype,
            norms={k: type(v).__name__ for k, v in m.named_modules() if "norm" in k},
            projections_in_out=shapes,
            lora=counts,
            eos=e.eos,
        ),
    )
    prompt = "What time is my appointment?"
    batch = e.encode([{"role": "user", "content": prompt}])
    out = m(**batch, use_cache=False, output_hidden_states=True)
    logits = out.logits[0].float()
    p = logits.double().softmax(-1)
    best = p[-1].topk(10).indices.tolist()
    save(
        "forward",
        dict(
            prompt=prompt,
            ids=batch.input_ids.tolist(),
            input_shape=list(batch.input_ids.shape),
            mask_shape=list(batch.attention_mask.shape),
            hidden_shapes=[list(out.hidden_states[i].shape) for i in (0, 12, 24)],
            logits_shape=list(out.logits.shape),
            probability_dtype=str(p.dtype),
            probability_sums=p.sum(-1).tolist(),
            top10=[
                dict(
                    id=i,
                    token=e.tok.decode([i]),
                    logit=logits[-1, i].item(),
                    probability=p[-1, i].item(),
                )
                for i in best
            ],
            greedy_id=logits[-1].argmax().item(),
        ),
    )
    torch.save(
        {"last_logits": logits[-1].clone(), "last_probabilities": p[-1].clone()},
        REPORT / "last_position.pt",
    )


if __name__ == "__main__":
    if "model" in sys.argv:
        architecture()
    else:
        save(
            "hardware",
            {
                **inspect(),
                "packages": {
                    k: version(k)
                    for k in [
                        "torch",
                        "transformers",
                        "huggingface-hub",
                        "numpy",
                        "psutil",
                        "safetensors",
                        "pydantic",
                        "pyyaml",
                        "pytest",
                        "ruff",
                        "mypy",
                    ]
                },
            },
        )
        tokens()
