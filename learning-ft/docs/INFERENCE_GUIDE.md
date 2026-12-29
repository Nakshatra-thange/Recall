# Local inference

Run from learning-ft in an editable uv environment. Python 3.12.10 and uv 0.9.28 were used here. The Linux lock selects CPU torch. No CUDA, adapters or credentials needed.

```sh
export UV_CACHE_DIR=.cache/uv
uv sync --locked
uv run python scripts/download.py
uv run recept infer --smoke --device cpu
uv run recept infer --prompt "Can I move my appointment?" --limit 24
uv run recept infer --interactive --device mps --dtype float16
uv run recept infer --sample --temperature 0.7 --top-k 20 --top-p 0.9 --seed 17 --prompt "Hello"
```

Run the download only for a new cache. It fetches seven files from the pinned public repository into .cache/qwen under its commit ID. A SHA-256 mismatch is a hard failure. Do not change hashes to accept a partial download. Inference reads local files only. No real appointments or tools are connected. Use fictional input. In interactive mode send an empty line to exit. Start a new session if history reaches the input limit.

## Python

```python
from recept.inference import Engine, Settings

engine = Engine("cpu", "float16")
result = engine.generate(
    [{"role": "user", "content": "Could I book a checkup?"}],
    Settings(limit=16, cache=True),
)
print(result.model_dump_json())
```

Use one instance per process and run processes serially. The CLI defaults to CPU and automatic dtype (FP16). Explicit auto device probes CUDA, MPS then CPU in order of reported availability and validates the chosen device. A failed operation raises an exception without falling through to another device. Benchmark with explicit names. Disable PYTORCH_ENABLE_MPS_FALLBACK. Small precision probes establish only matrix multiply and softmax correctness. Do not infer support for every model kernel.

Generation accepts 1–64 new tokens at batch one and rejects rendered prompts longer than 256 tokens. These are engineering caps. Never silently trim previous turns. Lower the limit for experiments under pressure. Stop on low memory, sustained swap growth, or a device allocation error. The 512 MiB available-memory floor is checked around loading, at request start and every eight decode steps. Monitoring is best effort and cannot prevent all OOMs. Avoid FP32 weights on the 8 GB host.

## Reproduction

```sh
uv run pytest -q
uv run pytest -m integration -s -q
uv run python scripts/inspect_phase1.py
uv run python scripts/inspect_phase1.py model
uv run python scripts/experiments.py explore
uv run python scripts/experiments.py benchmark --device cpu --dtype float16
uv run python scripts/experiments.py benchmark --device mps --dtype float16
```

Archive reports/phase1 before rerunning. Exploration refuses to overwrite existing JSONL. Benchmarks append a new device/precision key only and preserve failures. Inspection replaces same-name snapshots. The local last_position.pt holds only derived logits and probabilities and is excluded from Git. Regenerate it with the model inspection command. Read with torch.load using weights_only=True. Keep raw output IDs to recover boundaries stripped during text decoding.

For the BF16 comparison repeat each benchmark command with --dtype bfloat16 in its own process. After all measurements run uv run python scripts/check_reports.py to validate saved results.
