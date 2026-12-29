import gc
from collections.abc import Iterator
import pytest
import torch
from transformers import GenerationConfig
from recept.models import SPEC, tokenizer
from recept.inference import Engine, Settings, format_chat

pytestmark = pytest.mark.integration
CHAT = [dict(role="user", content="Hello, I need an appointment.")]


def test_tokenizer() -> None:
    tok = tokenizer()
    for text in ["नमस्ते", "book karo", "09:30"]:
        assert tok.decode(tok.encode(text, add_special_tokens=False)) == text
    rendered = format_chat(tok, CHAT)
    assert rendered.endswith("<|im_start|>assistant\n")
    assert tok.encode(rendered, add_special_tokens=False) == tok.apply_chat_template(
        CHAT, tokenize=True, add_generation_prompt=True
    )
    assert tok.eos_token_id == 151645 and tok.pad_token_id == 151643


@pytest.fixture(scope="module", params=["cpu", "mps"])
def engine(request: pytest.FixtureRequest) -> Iterator[Engine]:
    if request.param == "mps" and not torch.backends.mps.is_available():
        pytest.skip("MPS unavailable")
    e = Engine(request.param)
    yield e
    del e
    gc.collect()
    if request.param == "mps":
        torch.mps.empty_cache()


def test_forward(engine: Engine) -> None:
    assert engine.model.num_parameters() == SPEC.parameters
    assert not any(p.requires_grad for p in engine.model.parameters())
    with torch.inference_mode():
        batch = engine.encode(CHAT)
        out = engine.model(**batch, use_cache=False)
        assert out.logits.shape == (*batch.input_ids.shape, SPEC.vocab)
        assert torch.isfinite(out.logits).all()


def test_greedy(engine: Engine) -> None:
    a = engine.generate(CHAT, Settings(limit=8))
    b = engine.generate(CHAT, Settings(limit=8, cache=False))
    cfg = GenerationConfig(
        max_new_tokens=8,
        do_sample=False,
        repetition_penalty=1.0,
        use_cache=True,
        eos_token_id=engine.eos,
        pad_token_id=engine.tok.pad_token_id,
    )
    with torch.inference_mode():
        ids = engine.model.generate(**engine.encode(CHAT), generation_config=cfg)[
            0, a.prompt_tokens :
        ].tolist()
    print(engine.device, a.ids, b.ids, ids)
    assert a.ids == ids
    assert a.ids == b.ids
    assert engine.generate(CHAT, Settings(limit=8)).ids == a.ids


def test_seeded(engine: Engine) -> None:
    config = Settings(limit=3, sample=True, temperature=0.7, top_k=20, top_p=0.9)
    assert engine.generate(CHAT, config).ids == engine.generate(CHAT, config).ids


def test_multiturn_and_unicode() -> None:
    tok = tokenizer()
    chat = CHAT + [
        dict(role="assistant", content="What day?"),
        dict(role="user", content="Tuesday"),
    ]
    rendered = format_chat(tok, chat)
    assert rendered.count("<|im_start|>assistant") == 2
    assert tok.encode("Cafe\u0301") == tok.encode("Café")
    tools = [
        {
            "type": "function",
            "function": {"name": "lookup", "parameters": {"type": "object"}},
        }
    ]
    assert "<tools>" in format_chat(tok, chat, tools)


def test_prompt_cap(engine: Engine) -> None:
    with pytest.raises(ValueError, match="256"):
        engine.encode([dict(role="user", content=" very" * 300)])


@pytest.mark.parametrize(
    "text,limit",
    [
        ("नमस्ते, क्या आज समय है?", 4),
        ("Kal 4 baje possible hai?", 6),
        ("Repeat only OK", 1),
    ],
)
def test_multilingual_parity(engine: Engine, text: str, limit: int) -> None:
    messages = [dict(role="user", content=text)]
    a = engine.generate(messages, Settings(limit=limit))
    b = engine.generate(messages, Settings(limit=limit, cache=False))
    cfg = GenerationConfig(
        max_new_tokens=limit,
        do_sample=False,
        use_cache=True,
        eos_token_id=engine.eos,
        pad_token_id=engine.tok.pad_token_id,
    )
    with torch.inference_mode():
        ref = engine.model.generate(**engine.encode(messages), generation_config=cfg)[
            0, a.prompt_tokens :
        ].tolist()
    assert a.ids == b.ids == ref


def test_forward_probability_mass(engine: Engine) -> None:
    if engine.device != "cpu":
        return
    with torch.inference_mode():
        batch = engine.encode(
            [dict(role="user", content="What time is my appointment?")]
        )
        logits = engine.model(**batch, use_cache=False).logits[0].float()
        raw = logits.softmax(-1)
        fixed = raw / raw.sum(-1, keepdim=True)
        print(
            "Raw and normalized maximum mass errors",
            *(float((x.double().sum(-1) - 1).abs().max()) for x in [raw, fixed]),
        )
        assert (fixed.double().sum(-1) - 1).abs().max() < 1e-4
        assert torch.equal(fixed.argmax(-1), logits.argmax(-1))
