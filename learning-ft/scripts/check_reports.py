"""Verify internal consistency of completed Phase 1 measurements."""

import json
import math
from statistics import median
from typing import Any
from recept.models import REPORT, SPEC
from recept.inference import GenerationResult


def read(name: str) -> dict[str, Any]:
    return json.loads((REPORT / f"{name}.json").read_text())


def main() -> None:
    model = read("model_architecture")
    assert model["parameters"] == model["frozen"] == SPEC.parameters
    assert model["trainable"] == 0
    assert model["lora"]["q_proj,v_proj"]["8"] == 540672
    assert len(model["projections_in_out"]) == 168
    rows = read("tokenizer_inspection")["examples"]
    for example in rows.values():
        assert example["count"] == len(example["mask"]) == len(example["ids"])
    forward = read("forward")
    assert forward["logits_shape"] == forward["input_shape"] + [SPEC.vocab]
    assert all(abs(x - 1) < 1e-4 for x in forward["probability_sums"])
    assert forward["greedy_id"] == forward["top10"][0]["id"]
    cases = [
        json.loads(s)
        for s in (REPORT / "inference_outputs.jsonl").read_text().splitlines()
    ]
    assert len(cases) == len({x["case"] for x in cases}) == 16
    trials = [x["result"] for x in cases]
    runs = read("benchmark_results")
    assert runs["cpu/float16"]["status"] == "completed"
    for name, run in runs.items():
        if run["status"] != "completed":
            print(name, run["status"], run.get("reason"))
            continue
        assert len(run["groups"]) == 4
        for group in run["groups"]:
            measurements = group["trials"]
            assert len(measurements) == 3
            assert group["summary"]["latency_s"]["median"] == median(
                m["latency_s"] for m in measurements
            )
            trials.extend([group["warmup"], *measurements])
    for record in trials:
        r = GenerationResult.model_validate(record)
        assert r.revision == SPEC.revision
        assert r.total_tokens == r.prompt_tokens + r.completion_tokens
        assert len(r.ids) == r.completion_tokens <= r.config.limit
        assert 0 < r.prefill_s <= r.ttft_s <= r.latency_s
        assert math.isclose(r.throughput_tps, r.completion_tokens / r.latency_s)
        assert r.memory_bytes["rss"] > 0
        if r.device == "mps":
            assert r.memory_bytes["mps_allocated"] > 0
    print(f"Verified {len(trials)} results including warmups and exploratory cases.")


if __name__ == "__main__":
    main()
