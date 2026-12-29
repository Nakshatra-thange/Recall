import json
import hashlib
from pathlib import Path
from typing import Any, Literal
from time import perf_counter
from pydantic import BaseModel, Field
import torch
from recept.hardware import guard, select, sync

ROOT = Path(__file__).resolve().parents[3]
PRIMARY = "Qwen/Qwen2.5-0.5B-Instruct"
REPORT = ROOT / "reports/phase1"


class Spec(BaseModel):
    revision: str = Field(pattern="^[a-f0-9]{40}$")
    tokenizer_revision: str = Field(pattern="^[a-f0-9]{40}$")
    parameters: int = Field(gt=0)
    architecture: str
    license: Literal["apache-2.0"]
    context: int = Field(gt=0)
    vocab: int = Field(gt=0)
    storage: str
    weight_bytes_16bit: int
    loadable: bool
    cache: str | None
    probe_dtypes: list[str]


def registry() -> dict[str, Spec]:
    entries = json.loads((ROOT / "configs/models/registry.json").read_text())
    return {k: Spec.model_validate(v) for k, v in entries.items()}


SPEC = registry()[PRIMARY]
CACHE = ROOT / ".cache/qwen" / SPEC.revision


def verify(*, tokenizer_only: bool = False) -> None:
    for name, digest in json.loads(
        (ROOT / "configs/models/sha256.json").read_text()
    ).items():
        if tokenizer_only and name == "model.safetensors":
            continue
        with (CACHE / name).open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                raise ValueError(f"Invalid checkpoint file {name}")


def tokenizer() -> Any:
    from transformers import AutoTokenizer

    verify(tokenizer_only=True)

    if SPEC.revision != SPEC.tokenizer_revision:
        raise ValueError("Tokenizer mismatch")
    return AutoTokenizer.from_pretrained(
        str(CACHE), local_files_only=True, trust_remote_code=False
    )


def load(device: str, dtype: str) -> tuple[Any, Any, float]:
    from transformers import AutoModelForCausalLM

    device, dtype = select(device, dtype)
    if dtype not in SPEC.probe_dtypes or CACHE != ROOT / (SPEC.cache or ""):
        raise ValueError("Unknown cache or unregistered dtype")
    if not SPEC.loadable:
        raise ValueError("Metadata only")
    verify()
    tok = tokenizer()
    guard(device)
    sync(device)
    start = perf_counter()
    model = (
        AutoModelForCausalLM.from_pretrained(
            str(CACHE),
            local_files_only=True,
            use_safetensors=True,
            trust_remote_code=False,
            dtype=getattr(torch, dtype),
        )
        .eval()
        .requires_grad_(False)
        .to(device)
    )
    sync(device)
    duration = perf_counter() - start
    if (
        model.num_parameters() != SPEC.parameters
        or type(model).__name__ != SPEC.architecture
    ):
        raise ValueError("Architecture mismatch")
    guard(device)
    return model, tok, duration
