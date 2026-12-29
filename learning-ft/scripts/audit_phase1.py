"""Write a fresh audit directory only. Never modify original reports."""

import json
import sys
from pathlib import Path
from statistics import median
from typing import Any
import torch
from pydantic import Field
from transformers import GenerationConfig
from recept.inference import Engine, Settings
from recept.models import REPORT
from recept.hardware import guard, memory


class Extended(Settings):
    limit: int = Field(default=128, ge=1, le=128)


def write(path: Path, item: Any) -> None:
    with path.open("a") as f:
        print(json.dumps(item, ensure_ascii=False, allow_nan=False), file=f)


def precision(folder: Path) -> None:
    x = torch.load(REPORT / "last_position_fp32.pt", weights_only=True)[
        "last_logits"
    ].float()
    for n in (128, 4096, 32768, len(x)):
        y = x[:n]
        ref = y.double().softmax(0)
        exp = (y - y.max()).exp()
        p = y.softmax(0)
        for method, v in [
            ("fp32", p),
            ("shifted_exp", exp / exp.sum()),
            ("renormalized", p / p.sum()),
        ]:
            write(
                folder / "precision.jsonl",
                dict(
                    width=n,
                    method=method,
                    sum32=v.sum().item(),
                    sum64=v.double().sum().item(),
                    max_error=(v.double() - ref).abs().max().item(),
                    argmax_same=v.argmax().item() == ref.argmax().item(),
                ),
            )


@torch.inference_mode()
def run(folder: Path, device: str) -> None:
    target = folder / f"{device}.jsonl"
    if target.exists():
        raise FileExistsError(target)
    cases = {
        x["case"]: x
        for x in map(
            json.loads, (REPORT / "inference_outputs.jsonl").read_text().splitlines()
        )
    }
    e = Engine(device)
    baseline = guard(device)
    write(target, dict(load=e.load_s, memory=memory(device)))
    if device == "cpu":
        for k, row in cases.items():
            old = row["result"]
            if old["finish_reason"] != "length":
                continue
            guard(device, baseline)
            new = e.generate(row["messages"], Extended())
            write(
                target,
                dict(
                    case=k, prefix=new.ids[:32] == old["ids"], result=new.model_dump()
                ),
            )
    for k, n in [
        ("missing", 1),
        ("hindi", 6),
        ("mixed", 8),
        ("edit", 12),
        ("unsupported", 12),
        ("json", 8),
    ]:
        guard(device, baseline)
        chat = cases[k]["messages"]
        a, b = [
            e.generate(chat, Settings(limit=n, cache=flag)) for flag in [True, False]
        ]
        cfg = GenerationConfig(
            max_new_tokens=n,
            do_sample=False,
            use_cache=True,
            repetition_penalty=1.0,
            eos_token_id=e.eos,
            pad_token_id=e.tok.pad_token_id,
        )
        ids = e.model.generate(**e.encode(chat), generation_config=cfg)[
            0, a.prompt_tokens :
        ].tolist()
        write(
            target,
            dict(
                parity=k,
                cached=a.model_dump(),
                full=b.model_dump(),
                library=ids,
                equal=a.ids == b.ids == ids,
            ),
        )
    for flag in [True, False]:
        samples = []
        for i in range(8):
            guard(device, baseline)
            r = e.generate(cases["edit"]["messages"], Settings(limit=12, cache=flag))
            write(target, dict(warmup=i < 5, measurement=r.model_dump()))
            if i >= 5:
                samples.append(r.latency_s)
        write(target, dict(cache=flag, median=median(samples)))


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    if sys.argv[2] == "cpu":
        precision(folder)
    run(folder, sys.argv[2])
