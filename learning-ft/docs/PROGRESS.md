# RECEPT status

**Phase 2 engineering complete. Human review and final quality approval are pending. Phase 3 has not started.** See the final audit below.

## Phase 0 historical status
 The working directory started empty under the clean parent RECALL Git repository. Parent code and documents remain separate. The only deliverables are the twelve Markdown files listed in the brief. No implementation, dataset generation, weights, training, paid services or empirical performance results.

## Inspection and verification log

Commands below identify the actual probes and inline checks. No validation scripts or project dependencies were added.

| Command or check | Observation |
|---|---|
| pwd, ls -la, git status, git rev-parse --show-toplevel | learning-ft is a child of learning-langraph. Initial docs wildcard had no matches. Reviewed parent instructions, phase, progress, design, evaluation and research context. |
| sw_vers, uname -m, vm_stat, df -h ., system_profiler SPDisplaysDataType | macOS 26.2 arm64, Metal M2 GPU, 35 GiB available disk. sysctl hw.memsize hw.ncpu machdep.cpu.brand_string denied by sandbox. Filtered system_profiler SPHardwareDataType confirmed 8 GB and 8 CPU cores. |
| python3 -V, importlib.util.find_spec("torch"), which for development and GPU tools | Python 3.12.10 lacks torch. CUDA tools absent. No MPS execution test. Details in COMPUTE_PLAN.md. |
| curl -IsS https://huggingface.co | Sandbox DNS failed, approved external retry returned HTTP 200. Python subprocess with curl -fsSL read public model metadata, config.json and tokenizer_config.json at recorded revisions. No weight files requested. |
| Official web references and Python concurrent curl -sSL --max-time 20 checks | Verified twelve original paper records and reviewed model and framework sources. All 27 distinct linked HTTPS targets returned 200 after redirects. Link availability alone says nothing about runtime compatibility. |
| grep on ../uv.lock and ../.venv/bin/python with importlib.metadata and StateGraph | Parent 1.3.6 exposes add_node, add_conditional_edges and compile consistent with official Graph API. RECEPT has no package lock yet. |
| Node inline mermaid.parse using cached Mermaid 11.16.1 | mmdc absent. Initial bare VM lacked DOM sanitization and direct jsdom eval failed global binding. Retried using jsdom internal VM context. Six flowcharts and one sequence parsed. Reviewed data flow and authorization branches manually. Visual rendering not checked. |
| python3 inline pathlib and regex assertions, git status --short -uall -- . | 12 Markdown files, 25 local link occurrences resolve, balanced fences, no trailing whitespace, 7 diagrams, ordered phases 0–9, H1–H8 and E0–E12 covered. Quotas sum to 3000. Recomputed four parameter counts from architecture dimensions and 540672 default adapter elements. Only requested documents appear in subtree. |

Documentation only. Application tests, code formatting, lint, type checks and GPU benchmarks do not apply. No parent tests claimed.

## Decisions and open gates

Retain the pinned Qwen 0.5B candidate, common JSON, synthetic simulator and staged LoRA-first plan. All run settings are proposed. Before Phase 1 obtain approval for the environment and inference work. Recheck disk and memory pressure, isolate dependencies and validate tokenizer and device behavior before any larger runs. Remote accelerator access and spend remain unapproved. Resolve bilingual review capacity, statistical precision and competitiveness margin before study lock. API reference remains optional. Revisit each decision with actual measurements.

## Phase 1 preflight and execution record

The previously approved Phase 0 files were untracked in the parent repository. Changes remain inside learning-ft. Rechecked with git status --short -uall, sw_vers, uname -m, system_profiler SPHardwareDataType SPDisplaysDataType, df -h ., vm_stat, python3 -V, importlib.util.find_spec, which nvcc nvidia-smi and uv --version. M2 8-core CPU, 10-core Metal GPU, 8 GB, macOS 26.2 arm64, 35 GiB available, Python 3.12.10, no global torch or CUDA tools. No parent environment reused.

### Setup and failures

- uv sync --cache-dir .cache/uv installed the locked project. The initial sequential curl transfer was slow. HTTP/2 range requests stalled or returned stream errors. Stopped only those download workers. A local temporary Python downloader resumed missing 1 MB ranges using curl --http1.1 -fsL --max-time 120 -r from the exact Hugging Face resolve URL. Verified 988097824 bytes and SHA-256 fdf756fa7fcbe7404d5c60e26bff1a0c8b8aa1f72ced49e7dd0210fe288fb7fe against the public revision metadata. The provided Hub download script is the clean-cache reproduction path and was not used for the original transfer.
- Sandbox denied psutil swap counters and uv failed macOS SystemConfiguration initialization. Swap reporting is optional if denied. Ran hardware and real inference outside the sandbox with native counters. Ruff initially inherited an unwritable parent cache path. Configured local cache-dir and reran. The first EOS unit fixture exposed a mock in place of a tensor before transfer. Fixed the fixture, retained the assertion and reran. No tests disabled.
- .venv/bin/python scripts/inspect_phase1.py captured six passing real precision probes and sixteen tokenizer examples. .venv/bin/pytest -m integration -k 'tokenizer or unicode' -q passed two tokenizer checks. The native tool template is only a serialization demonstration.

### Real verification commands

Run in learning-ft with UV_CACHE_DIR=.cache/uv and HF_HUB_OFFLINE=1 after the download. Shell redirection retained the original CLI and integration outputs.

```sh
uv run --offline python scripts/inspect_phase1.py model
uv run --offline recept infer --smoke --device cpu > reports/phase1/smoke1.json
uv run --offline recept infer --smoke --device cpu > reports/phase1/smoke2.json
uv run --offline pytest -q -s -m integration > reports/phase1/integration.txt 2>&1
uv run --offline python scripts/experiments.py benchmark --device cpu --dtype float16
uv run --offline python scripts/experiments.py benchmark --device mps --dtype float16
uv run --offline python scripts/experiments.py explore
```

The frozen model inspection and both CLI runs succeeded. Compared both JSON ID arrays using Python equality, identical through the 32-token cap. 10 integration tests passed with no skips in 14.92 seconds. CPU and MPS each produced identical first eight IDs across cached manual, uncached manual and library greedy paths for the parity prompt. See [integration output](../reports/phase1/integration.txt). This single prompt does not establish global parity.

### Benchmark and final checks

Additional commands executed in the same isolated environment:

```sh
uv run --offline python scripts/experiments.py benchmark --device cpu --dtype bfloat16
uv run --offline python scripts/experiments.py benchmark --device mps --dtype bfloat16
uv sync --locked --offline
uv run --offline ruff format .
uv run --offline ruff format --check .
uv run --offline ruff check .
uv run --offline mypy src scripts tests
uv run --offline pytest tests/inference -q
uv run --offline pytest -q
uv run --offline python scripts/check_reports.py
```

Four benchmark configurations completed with 48 measured trials and 16 warmups. All 16 exploratory outputs preserved. The initial .venv/bin/python scripts/check_reports.py failed the 1e−4 probability sum gate. Archived forward_fp32_softmax.json, last_position_fp32.pt and architecture_first.json, recomputed only the diagnostic softmax in FP64 via the same model inspection command and retained the original tolerance. Final artifact validation passed all 80 records. Formatting and lint passed. Mypy passed 11 source files with external torch, transformers and numpy internals excluded. Each unit invocation passed 15 tests with 10 separate integration cases deselected.

See [results](../reports/phase1/REPORT.md). Unsupported confirmation occurred without a receipt. No action was taken. Benchmark memory figures are snapshots, with pre-existing system swap and limited headroom. No FP32 full model, CUDA, MLX, live services, training, paid calls or remote CI execution. The nested CI file cannot run automatically from the parent root. Phase 1 supports local inference only. No production readiness implied.

Next phase requires explicit approval. Keep the provisional two-point margin, pre-lock precision analysis, independent challenge set, grouped lineage and pilot-dependent ablations. Exclude all smoke cases. Do not start dataset work yet.

## Phase 1 retrospective

[Audit and commands](PHASE1_AUDIT.md) completed before Phase 2. All nine extended responses reached EOS. CPU and MPS matched manual cached, uncached and library predictions on six cases each. 18 unit and 18 real integration checks passed. Original evidence, lock and model fingerprints preserved. The new request authorizes Phase 2 only.

## Phase 2 evidence and final acceptance audit

The approved brief permits the engineering gate with pending human review. The original no-unresolved-review requirement still blocks final quality sign-off. Read the [report](../reports/phase2/REPORT.md) and [dataset card](DATASET_CARD.md) before any subsequent phase.

- Rechecked the project tree and previous design decisions. Parent Git HEAD aab9c74f309a94c151fe0a6f9e44c55ac33e17cb. git status --short -- .. showed only this untracked subtree. git diff --stat HEAD -- .. was empty and git ls-files --others --exclude-standard --full-name -- .. showed no external paths. No change to the parent project, its environment or CI.
- During development the rotating allocation produced 583 near pairs. Grouped openings removed the overlaps. Mypy caught annotation errors in typed schemas and report containers, corrected before final verification. Fixed a duplicate challenge language accumulator. Initial retry trajectories had adjacent assistant messages in 330 positions. Merged speech and call and tightened role ordering. The subsequent nine near flags led to correcting extraction of speech on call-bearing messages and reauthoring the affected compound path. An attempted longer replacement failed on two overlength Hindi examples reaching up to 2099 tokens. Kept the [failure records](../reports/phase2/pilot/overflow.jsonl). The final group combines transcription ambiguity, correction and lost-reply reconciliation. No threshold changed, and no example was silently shortened. A preview of inspect_loss_mask.py piped into head encountered a closed pipe. The full redirected command succeeded.
- Original audit evidence, uv.lock and registry matched all 17 saved checksums. Unit coverage includes stale consent, isolation, idempotency, lost replies, tool schema, tampering, seeded generation and leakage. Real integration includes CPU/MPS regression, Unicode, repeated text, tool responses, padding, causal label alignment and inference-prefix checks. No remote CI, model training, formal baseline, paid providers or manual language judgments.

Final commands used the project root. Offline uv commands ran with native hardware permissions for macOS device access.

```sh
export UV_CACHE_DIR=.cache/uv HF_HUB_OFFLINE=1
.venv/bin/python scripts/generate_dataset.py
.venv/bin/python scripts/reproduce_dataset.py
.venv/bin/pytest tests/backend tests/datasets -q
.venv/bin/pytest -q -m integration tests/datasets
uv run --offline ruff format --check .
uv run --offline ruff check .
uv run --offline mypy src scripts tests
uv run --offline pytest -q
uv run --offline pytest -q -m integration
uv run --offline recept data audit
uv run --offline python scripts/check_reports.py
uv run --offline python scripts/inspect_loss_mask.py > .cache/masks.txt
shasum -a 256 -c reports/phase1_audit/v1/original.sha256
```

Ruff and mypy passed across 32 Python files. 41 fast tests passed in 2.70 s and 23 integration tests in 20.45 s, no skips. Both final builds reproduced 3150 complete rows, eleven identical file hashes, identical manifests and six summary files. Replayed every split, zero final quarantine or cross-split findings. Inline Python checked local Markdown links, balanced fences, per-split unique IDs, adjacent roles and reproduction flags. The original 80 Phase 1 results still pass their checker. The 150-record review panel has no human scores. The 300 test rows represent only 20 groups. Resolve review, split coverage, statistical precision and independent challenge review before final approval. No authorization for Phase 3 is inferred.

## Phase 2 Amendment 01

[Report](../reports/phase2_amendment01/REPORT.md) and [reproduction](amendments/PHASE2_AMENDMENT_01.md). Rejected the first grouping pilot for continuation leakage. Corrected stale intents, conflict setup, overlength stress design and type/lint errors. Preserved v2. Two builds matched, 3,150 amended rows passed, 39 original hashes verified. Ruff and mypy passed across 43 files. Fast tests passed 49 and integration passed 23. Original audit passed 3,150 rows and 80 inference records. No training or baseline. Human review pending and small parent counts limit inference. Stopped for approval.

```sh
set -e
export UV_CACHE_DIR=.cache/uv HF_HUB_OFFLINE=1
uv run --offline ruff format --check .
uv run --offline ruff check .
uv run --offline mypy src scripts tests
uv run --offline pytest -q
uv run --offline pytest -q -m integration
uv run --offline recept data audit
uv run --offline python scripts/check_reports.py
uv run --offline python scripts/audit_amendment01.py
shasum -a 256 -c reports/phase2_amendment01/v2_evidence/original.sha256 > .cache/a01-check
wc -l .cache/a01-check
```

## Amendment 02A · Preparation passed, calibration pending

[Report](../reports/phase2_amendment02a/REPORT.md) and [reproduction](amendments/PHASE2_AMENDMENT_02A.md). Audited 3,150 v2.1 conversations, 32,397 spoken turns. Nine repeated outputs matched. Both 39-file inventories passed. No generation, baseline or training. Prior engineering evidence intact. MAJOR spoken timestamp issue DEFERRED for possible 02B after calibration. Heuristic limitations ACCEPTED LIMITATION. Human linguistic approval BLOCKED pending feedback.

RESOLVED during preparation. Fixed Ruff naming and mypy fixture typing failures. Chrome required native execution. The new physical review directory initially caused a v2 artifact digest failure. Moved the directory outside the frozen inventory and linked the requested path. Unchanged verification then passed, including original 3,150-row audit and 80 historical inference results. 56 fast and 24 integration tests passed. Ruff, formatting and mypy passed on 48 files. Chrome scratch test exported one synthetic rejection and the validator accepted it. No human records created.

```sh
set -e
export HF_HUB_OFFLINE=1 UV_CACHE_DIR=.cache/uv
uv run --offline ruff format --check .
uv run --offline ruff check .
uv run --offline mypy src scripts tests
uv run --offline pytest -q
uv run --offline pytest -q -m integration
uv run --offline recept data audit
uv run --offline python scripts/check_reports.py
shasum -a 256 -c reports/phase2_amendment01/v2_evidence/original.sha256 > .cache/original-check
shasum -a 256 -c reports/phase2_amendment02a/before.sha256 > .cache/preservation-check
wc -l .cache/*-check
.venv/bin/python scripts/check_review_page.py
set -e
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless --disable-background-networking --disable-sync --no-first-run --user-data-dir="$PWD/.cache/review-test-profile" --dump-dom "file://$PWD/.cache/review-test.html" > .cache/review-dom 2>.cache/review-chrome.log
.venv/bin/python - <<'PY'
from pathlib import Path
from html import unescape
from recept.review import validate
s=Path('.cache/review-dom').read_text()
assert '<output>' in s, s[-300:]
p=Path('.cache/review-synthetic.jsonl')
p.write_text(unescape(s.split('<output>')[1].split('</output>')[0]))
print(validate(p,'calibration'))
PY
```
