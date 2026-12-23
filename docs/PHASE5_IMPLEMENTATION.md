# Phase 5 implementation and reproduction

Start with [preflight](PHASE5_PREFLIGHT.md), [protocol](EXPERIMENT_PROTOCOL.md), [data](DATASET_CARD.md) and [conditions](BASELINES.md). The frozen pre-evaluation commit baseline was cc1efae. Changes in this phase live in the evaluation package, Swift helper, tests, console and documentation. No changes to production Python routing or storage.

## Rebuild reports without inference

From the root with Python 3.12, python -m eval.report checks hashes, job counts and pairing, then writes [aggregate JSON](../eval/runs/summary.json) and the [failure index](../eval/runs/failures.jsonl). Run npm ci --prefix web and npm run build --prefix web to package the recorded trials. Follow the [console instructions](../README.md). Expand Research evaluation. The dynamic chunk includes only named synthetic runs. Never add sensitive inputs to the fixtures.

## Fresh trials

Use the native environment and the isolated test database described in the README. Cache sentence-transformers/all-MiniLM-L6-v2 with the revision in [baselines](BASELINES.md) under Hugging Face main. The runner refuses network model downloads. The local speech test separately needs macOS say and the cached Systran/faster-whisper-base snapshot. Source trusted local settings privately. The commands assume POSTGRES_PASSWORD is exported.

```sh
UV_PROJECT_ENVIRONMENT=.voice-venv uv sync --locked --extra local-embeddings --python 3.12 --managed-python
source .voice-venv/bin/activate
export PYTHONPATH="$PWD/src:$PWD" HF_HUB_OFFLINE=1
export RECALL_DB_TEST=1
docker compose up -d --wait test
pytest -q
mkdir -p /tmp/recall-replication
out=/tmp/recall-replication
for e in E1 E3 E4 E5; do
  python -m eval.study "$out/$e" --experiment "$e"
done
python -m eval.recovery "$out/recovery.jsonl"
python eval/voice.py > "$out/offline.json"
python eval/speech.py "$out/wav" > "$out/batch.jsonl"
swiftc -parse-as-library -module-cache-path /tmp/recall-swift tools/RecallModel.swift -o /tmp/recall-study
RECALL_APPLE_BIN=/tmp/recall-study python -m eval.study "$out/apple" --model apple --repeat 3
RECALL_APPLE_BIN=/tmp/recall-study python -m eval.study "$out/speechless" --experiment E4 --model apple
python -m eval.report "$out"
```

Skip Mac-only commands for rules-only replication. The report processes each immediate child with a raw.jsonl. Use a second argument for a different compatible dataset. E2 and E8 are overlapping subsets of E1, available directly via --experiment E2 or E8. Use --split dev, --dataset PATH, --arms B D, --seed 51, --repeat 1 and --workers 1 as needed. The concurrency ceiling is one job per process. Independent study processes overlapped on this machine. Use separate output directories. --resume requires matching manifest and complete JSON lines, skips recorded errors and restarts missing jobs. Keep code and model assets fixed. Recovery appends missing condition/point pairs. An unexpected subprocess exit stops recovery with a traceback. No automatic fallback. Remote uses configured chat transport only with --model remote and must be reported separately.

[Runner](../eval/study.py) records prompt v1, model identifier, OS, lock hash, embedding snapshot, ordering and raw responses. [Swift](../tools/RecallModel.swift) adds greedy Resolve output with a single integer source. Apple SystemLanguageModel.default exposes no stable weights revision here. Latency includes helper startup and parsing. Each trial replays history outside online timing. First measured job is flagged cold even though embedding weights have been warmed. Trace IDs and wall times vary. The budget is evidence-only. No provider token counts were available.

[Statistics](../eval/report.py) uses nearest-rank p95, population SD and persona-paired intervals. Missing spans stay missing. The E4 raw wrong flag checks base IDs only. The aggregate also counts newly appended distractor IDs as wrong. This diagnostic correction leaves every success and original first failure unchanged. Inspect cold and warm distributions separately. See [report](RESEARCH_REPORT.md).

## Fault conditions

[Recovery runner](../eval/recovery.py) launches one child per point, checks exit 73 and resumes with a new service. The durable owner registry, initial input, advisory locks, approval fingerprint, inventory checks and provider remain shared. The volatile graph uses InMemorySaver. Its initial search can restart from the registry, but a lost approval cannot be reconstructed. Checkpoint-only keeps PostgreSQL snapshots. Both comparison arms substitute a test-only dispatch without a durable local ledger. Before and after ledger bracket key creation and after success means acknowledgment before graph persistence. The full arm uses the production test service. Independent commits use unique provider keys. Bare dispatch counts are reconstructed from deterministic fault position and completion, ledger attempts come from stored actions. Recovery latency covers resume only, excluding process launch and subsequent fresh selection/approval. See [raw recoveries](../eval/runs/recovery.jsonl). The independent [Phase 3 suite](PHASE3_EVALUATION.md) also tests unresolved holds, concurrency and stale approvals.
