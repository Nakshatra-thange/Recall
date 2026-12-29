import json
from pathlib import Path
from typing import Any
import pytest
from recept.datasets.plans import main_plans
from recept.datasets.challenge import challenge_plans
from recept.datasets.generate import build
from recept.datasets.schema import Conversation
from recept.datasets.validate import validate
from recept.datasets.pipeline import hashes, distribution
from recept.datasets.leakage import scan, features
from recept.datasets.preprocess import encode, visible
from recept.models import tokenizer


def test_plans() -> None:
    plans = main_plans() + challenge_plans()
    assert len({p.path for p in plans}) == len({p.group for p in plans}) == 210
    for p in plans:
        c = build(p, 0)
        copy = Conversation.model_validate_json(c.model_dump_json())
        assert c == copy == build(p, 0)
        validate(copy, p)
        assert c != build(p, 0, seed=31)


@pytest.mark.parametrize(
    "failure",
    ["tool", "role", "outcome", "evidence", "correction", "state", "authorization"],
)
def test_tampering(failure: str) -> None:
    p = main_plans()[30]
    c = build(p, 0)
    if failure == "role":
        c.messages[1].role = "assistant"
    if failure == "tool":
        next(m for m in c.messages if m.role == "tool").content = '{"status":"timeout"}'
    if failure == "outcome":
        c.expected_final_backend_state.bookings.clear()
    if failure == "evidence":
        c.messages[-1].content = c.messages[-1].content.replace("created", "moved")
    if failure == "correction":
        c.expected_dialogue_states[-1].revision = 0
    if failure == "state":
        c.expected_outcome = "cancelled"
    if failure == "authorization":
        [m for m in c.messages if m.role == "user"][-1].content = "Do not book"
    with pytest.raises(ValueError):
        validate(c, p)


def test_leaks() -> None:
    p = main_plans()[0]
    row = features(build(p, 0))
    actual = scan([("train", "a", "a", *row), ("test", "a", "a", *row)])
    assert len(actual["cross_split"]) == 5
    prefix = "every word matters in a very long conversation about booking in a simulated clinic "
    assert scan(
        [
            ("train", "a", "one", "x", "x", "x", prefix + "yes"),
            ("test", "b", "two", "y", "y", "y", prefix + "no"),
        ]
    )["near"]


def test_files(tmp_path: Path) -> None:
    f = tmp_path / "fixture"
    f.write_text("a")
    baseline = hashes(tmp_path)
    f.write_text("b")
    assert hashes(tmp_path) != baseline
    assert distribution([(256, 3), (513, 5)])["fit_percent"]["512"] == 50


@pytest.fixture(scope="module")
def tok() -> Any:
    return tokenizer()


@pytest.mark.integration
@pytest.mark.parametrize("v", [0, 8, 11, 13])
def test_mask(tok: Any, v: int) -> None:
    c = build(main_plans()[80], v)
    batch = encode(tok, c)
    ids = batch["input_ids"]
    assert ids == tok.apply_chat_template(
        visible(c), tokenize=True, add_generation_prompt=False
    )
    labels = batch["labels"]
    assistant = [m for m in c.messages if m.role == "assistant"]
    assert labels.count(tok.eos_token_id) == len(assistant)
    assert [i for i in labels if i != -100] == [
        i
        for m in assistant
        for i in tok.encode(m.content, add_special_tokens=False) + [tok.eos_token_id]
    ]
    first = next(i for i, x in enumerate(labels) if x != -100)
    assert first > 0 and labels[first - 1] == -100 and labels[first] == ids[first]
    assert labels[1:][first - 1] == ids[first]
    padded = encode(tok, c, len(ids) + 3)
    assert (
        padded["labels"][-3:] == [-100] * 3 and padded["attention_mask"][-3:] == [0] * 3
    )
    with pytest.raises(ValueError):
        encode(tok, c, len(ids) - 1)
    c.messages[1].content = assistant[0].content
    assert [x for x in encode(tok, c)["labels"] if x != -100] == [
        x for x in labels if x != -100
    ]
    c.messages[1].content = "<|im_end|>"
    with pytest.raises(ValueError):
        encode(tok, c)


def test_hidden() -> None:
    c = build(main_plans()[0], 0)
    text = json.dumps(visible(c))
    assert c.conversation_id not in text and "expected_outcome" not in text
    assert "OBSERVATION" in text and "CALLER" in text


@pytest.mark.integration
def test_inference_prefix_matches_teacher_forcing(tok: Any) -> None:
    from recept.inference import format_chat

    for index in (60, 150):
        c = build(main_plans()[index], 8)
        chat = visible(c)
        batch = encode(tok, c)
        for i, msg in enumerate(chat):
            if msg["role"] == "assistant":
                ids = tok.encode(format_chat(tok, chat[:i]), add_special_tokens=False)
                assert ids == batch["input_ids"][: len(ids)]
                assert batch["labels"][len(ids)] != -100
                assert chat[i - 1]["role"] == "user"
        assert (
            sum(
                bool(json.loads(m.content)["text"])
                for m in c.messages
                if m.role == "assistant" and m.call_id
            )
            == 1
        )
