from typing import Any
from unittest.mock import Mock
import pytest
import torch
from pydantic import ValidationError
from recept.hardware import select
from recept.models import PRIMARY, SPEC, Spec, registry
from recept.inference import (
    Settings,
    GenerationResult,
    choose,
    probabilities,
    rate,
    stopped,
    format_chat,
)


def test_devices(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "recept.hardware.devices", lambda: dict(cpu=True, cuda=False, mps=False)
    )
    assert select() == ("cpu", "float16")
    with pytest.raises(ValueError):
        select("mps")
    with pytest.raises(ValueError):
        select("cpu", "int4")


def test_registry() -> None:
    assert [k for k, v in registry().items() if v.loadable] == [PRIMARY]
    assert SPEC.weight_bytes_16bit == 2 * SPEC.parameters
    with pytest.raises(ValidationError):
        Spec.model_validate({**SPEC.model_dump(), "revision": "main"})


@pytest.mark.parametrize(
    "kwargs",
    [
        {"top_p": 0.0},
        {"temperature": 0.0},
        {"limit": 65},
        {"limit": 0},
        {"top_k": -1},
        {"seed": -1},
        {"temperature": float("nan")},
    ],
)
def test_invalid(kwargs: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        Settings(**kwargs)


def test_chat() -> None:
    tok = Mock(all_special_tokens=["<|im_end|>"])
    tok.apply_chat_template.return_value = "rendered"
    msgs = [dict(role="user", content="hello")]
    assert format_chat(tok, msgs) == "rendered"
    tok.apply_chat_template.assert_called_once_with(
        msgs, tools=None, tokenize=False, add_generation_prompt=True
    )
    with pytest.raises(ValueError):
        format_chat(tok, [dict(role="user", content="<|im_end|>")])


def test_decoding() -> None:
    x = torch.tensor([1.0, 3.0, 2.0])
    assert choose(x, Settings(), torch.Generator()) == 1
    assert probabilities(x, Settings(top_k=2))[0] == 0
    assert probabilities(x, Settings(top_p=0.6)).tolist() == [0, 1, 0]
    assert probabilities(x, Settings(top_p=0.8))[2] > 0
    assert probabilities(x, Settings(temperature=2.0))[1] < x.softmax(0)[1]
    c = Settings(sample=True, temperature=0.8)
    assert choose(x, c, torch.Generator().manual_seed(12)) == choose(
        x, c, torch.Generator().manual_seed(12)
    )
    assert stopped(2, [1, 2]) and not stopped(3, [1, 2])


def test_metrics() -> None:
    assert rate(4, 1, 2.5) == 2
    assert rate(1, 1, 1) is None
    assert rate(4, 1, 1) is None


def test_serialization() -> None:
    result = GenerationResult(
        text="hi",
        ids=[1],
        prompt_tokens=5,
        completion_tokens=1,
        total_tokens=6,
        device="cpu",
        dtype="float16",
        config=Settings(),
        finish_reason="length",
        latency_s=0.5,
        prefill_s=0.2,
        ttft_s=0.3,
        decode_tps=None,
        throughput_tps=2,
        memory_bytes={},
    )
    assert GenerationResult.model_validate_json(result.model_dump_json()) == result


def test_eos_immediately_stops_loop() -> None:
    from recept.inference import Engine

    engine = object.__new__(Engine)
    engine.device = "cpu"
    engine.dtype = "float32"
    engine.eos = [2]
    engine.tok = Mock(all_special_tokens=[])
    engine.tok.decode.return_value = ""
    engine.tok.return_value = Mock(
        input_ids=torch.tensor([[1]]), attention_mask=torch.tensor([[1]])
    )
    engine.tok.return_value.to.return_value = engine.tok.return_value
    engine.model = Mock(
        return_value=Mock(
            logits=torch.tensor([[[0.0, 1.0, 2.0]]]), past_key_values=None
        )
    )
    result = engine.generate([dict(role="user", content="Hello")], Settings(limit=4))
    assert result.ids == [2] and result.finish_reason == "eos"
    assert engine.model.call_count == 1 and result.decode_tps is None


def test_low_memory(monkeypatch: pytest.MonkeyPatch) -> None:
    from recept.hardware import guard

    monkeypatch.setattr("recept.hardware.memory", lambda device: {"available": 100})
    with pytest.raises(MemoryError):
        guard("cpu")


def test_swap_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    from recept.hardware import guard

    monkeypatch.setattr(
        "recept.hardware.memory", lambda _: dict(available=2**31, swap_used=2**30)
    )
    with pytest.raises(MemoryError, match="swap"):
        guard("cpu", 0)


def test_full_vocab_sampling() -> None:
    scores = torch.linspace(-10, 10, SPEC.vocab)
    p = probabilities(scores, Settings(sample=True))
    assert abs(float(p.double().sum()) - 1) < 1e-6
    assert int(p.argmax()) == SPEC.vocab - 1


def test_corrupt_tokenizer(tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    import recept.models as models

    monkeypatch.setattr(models, "CACHE", tmp_path)
    (tmp_path / "config.json").write_text("{}")
    with pytest.raises(ValueError, match="Invalid checkpoint"):
        models.tokenizer()
