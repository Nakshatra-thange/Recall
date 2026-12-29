# Pre-Phase 2 retrospective

Scope covers the original source tree, pinned environment, tests, experimental scripts and [reported measurements](../reports/phase1/REPORT.md). The original [hash inventory](../reports/phase1_audit/v1/original.sha256) includes ignored diagnostic tensors as well as reports, lock and model manifests. New evidence lives separately under reports/phase1_audit/v1. No prompt, saved response or original measurement was repaired.

| Severity and disposition | Finding and cause | Change, evidence or next owner |
|---|---|---|
| High · RESOLVED | 9/16 outputs were budget-censored. A short engineering cap cut through sentences and multilingual spans. | [CPU reruns](../reports/phase1_audit/v1/cpu.jsonl) use the original messages and an audit-only 128-token cap. All nine retained the exact first 32 IDs and reached EOS. Greeting 35, booking 54, missing fields 54, cancel 64, Hindi 53, outside domain 40, timeout 64, refusal 33, handoff 65 tokens including EOS. Normal CLI bounds unchanged. |
| High · ACCEPTED LIMITATION | The original unsupported confirmation, stale Monday, Hinglish echo and Markdown-wrapped JSON all reached EOS already. Longer generation cannot fix these. The completed Hindi response still fails to answer the caller. | Keep failures in [original output](../reports/phase1/inference_outputs.jsonl). Phase 2 teaches correct trajectories. Phase 3 must score raw errors before enforcing server safeguards. No live actions. |
| High · RESOLVED | Standalone tokenizer bypassed hash verification. | Verify all six non-weight assets on tokenizer load. Corruption test rejects changed bytes. Full loading verifies the seven pinned files, including 0.5B safetensors. Pin 7ae557604adf67be50417f59c2c2f167def9a775 for both. |
| Medium · RESOLVED | Original FP32 row-sum error reached 2.18e−4. Moving the diagnostic to FP64 did not localize it. | [Controlled reduction study](../reports/phase1_audit/v1/precision.jsonl) and full-row regression below. Normalize FP32 sampling weights before nucleus filtering and after masking. |
| High · RESOLVED | Memory checks every eight tokens missed sustained swap growth. | Check every four and at completion, retain 512 MiB floor and stop on over 512 MiB system swap growth per request, also across audit trials. Simulated pressure tests exercise abort. Failed runs propagate errors. |
| Medium · ACCEPTED LIMITATION | OS metrics can be unavailable or include other apps. A single kernel can exceed headroom between checks. | Run serially in separate processes, no automatic retry. End-of-request RSS, available and MPS counters remain snapshots, never summed. Phase 5 needs training peak counters before scaling. |
| Medium · RESOLVED | Initial parity covered only one English prefix. | Multilingual, multi-turn, short limit and EOS checks use explicit library configuration and compare exact IDs on each device. New sampling tests cover full vocabulary and both EOS paths remain covered by engine tests. |
| Medium · DEFERRED | One warmup and three trials, different prompts and output limits, fixed ordering and cache state confound broad performance claims. | Matched edit case rerun with five warmups per cache mode. Phase 3 must randomize order and control lengths separately. No tail or cold-start generalization. |
| Medium · ACCEPTED LIMITATION | Nested GitHub Actions workflow is undiscoverable at the parent root. Linux CPU wheels and remote CI were not run. | Preserve parent isolation. Recheck CI on independent repository extraction before Phase 9. Local locked sync and dependency check cover this Mac only. |
| Low · DEFERRED | Editable checkout paths and ignored raw tensors prevent stand-alone wheel reproduction. External libraries have partial type coverage. | Phase 9 release packaging must include registry resources and a licensed retrieval guide. Keep weights out of Git. |

## Numerical diagnosis

The saved final logits at 151936 entries produced mass 1.000071406 in FP32. Summing those same probabilities in FP64 still gave 1.000071368. The discrepancy is already present in the softmax output. Explicit max-shifted exponentiation and division in FP32 gave 1.000000043 when measured in double. Renormalization gave 0.999999941 and lowered maximum absolute per-token disagreement with the double reference from 2.91e−5 to 3.61e−8 or less. Argmax stayed fixed. This is consistent with numerical accumulation in this wide CPU softmax path. No specific kernel internals are assumed. A universal 1e−4 gate on uncorrected FP32 was too strong here. Keep that gate on the normalized distribution and retain the raw diagnostic. Greedy generation uses logits directly.

## Reproduction

Run with UV_CACHE_DIR=.cache/uv and HF_HUB_OFFLINE=1. Use an empty version directory for new runs. The v1 commands used the following paths.

```sh
uv sync --locked --offline
uv pip check --offline
.venv/bin/python scripts/check_reports.py
.venv/bin/python scripts/audit_phase1.py reports/phase1_audit/v1 cpu
.venv/bin/python scripts/audit_phase1.py reports/phase1_audit/v1 mps
.venv/bin/ruff format --check .
.venv/bin/ruff check .
.venv/bin/mypy src scripts tests
.venv/bin/pytest -q tests/inference
.venv/bin/pytest -q -s -m integration tests/inference
shasum -a 256 -c reports/phase1_audit/v1/original.sha256
```

The original checker accepted 80 records. It verifies consistency and cannot independently establish correctness. Locked sync audited 40 installed packages. The model hash manifest is local evidence, with the upstream digest recorded in the original progress log.

## Gate result

18 unit and [18 real integration tests](../reports/phase1_audit/v1/tests.txt) passed. Across 35 positions the maximum error in double summation fell from 0.000217663 to 0.000000235 with the FP32 fix. All 12 device/prompt comparisons matched exact token IDs including four early EOS cases. The edit prompt's median total latency in seconds cached/uncached was 0.571/3.077 on CPU and 0.210/0.395 on [MPS](../reports/phase1_audit/v1/mps.jsonl). The first-token clock includes rendering and ends at synchronized token selection. Prefill ends after synchronized forward. Decode rate excludes the first token. These short FP16 reruns include the new memory checks and cannot isolate system load. Ruff format, lint and mypy passed 12 files. No unresolved Phase 1 engineering blocker remains for dataset work.
