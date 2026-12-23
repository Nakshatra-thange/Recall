# Project progress

Phase 4 approved for progression. Phase 5 evaluated locally and ready for review. Live cloud verification remains blocked.

| Phase | Status | Evidence required to exit |
| --- | --- | --- |
| 1 — Stateful LangGraph foundations | Complete | Six text scripts, isolation and bounded traces |
| 2 — Persistent memory architecture | Complete | Scoped memory fixtures and retrieval measurements |
| 3 — Durable execution and recovery | Complete | Crash, authorization and concurrency traces |
| 4 — Real-time voice integration | Local checks passed, cloud blocked | Audio replay and cancellation timing |
| 5 — Evaluation and research | Local report complete, cloud blocked | Paired A–D report and reproducible runs |

Use the [phase gates](BUILD_PHASES.md). For every update record scope, revision, commands, pass and failure counts, measured metrics, limitations, outstanding decisions and approval status.

## Phase 0 evidence

Initial inspection with pwd, ls -la and git status --short found an empty directory without Git metadata or existing instructions. Reviewed nine arXiv records and official Python framework guides linked in [research](RESEARCH.md) and [architecture](ARCHITECTURE.md).

Documentation validation uses a Python pathlib scan for file inventory, local links, balanced fences, diagram count and phase coverage, plus manual review of terminology and gates. Mermaid CLI and Markdown lint were unavailable. Diagram rendering remains unverified. Application tests, formatting and type checks do not apply to this documentation-only workspace.

Open decisions include caller authentication and account linking, retention periods, provider reconciliation guarantees, and latency and token budgets. Synthetic identities and read-only tools allow Phase 1 to proceed once approved.

Python 3 validation passed for seven files, 16 local links, balanced fences, five Mermaid blocks and all five phases in both plan and tracker.

## Phase 1 evidence

Local working tree on the initial Git branch, no commit. uv 0.9.28 selected Python 3.12.11. Locked LangGraph 1.3.6. See [implementation](PHASE1_IMPLEMENTATION.md), [results](phase1-results.jsonl) and [correction trace](phase1-correction.jsonl).

- uv sync --locked --python 3.12 installed the environment. Initial sandbox restrictions on Git initialization and dependency access were resolved with approved commands.
- Initial mypy errors around Pydantic and async registration and Ruff findings were fixed. Ruff format and lint, strict mypy and pytest -q passed locally with 34 tests, zero failures. GitHub Actions configured but not run remotely.
- With PYTHONPATH=src, python -m recall.cli --demo conversation --debug and interactive thread switching, inspection and reset were exercised. python -m recall.scenarios matched expected outcomes for 11/11 turns, including intentional failures. 70/70 labeled slot values including nulls, 2/2 corrections, 11/11 tool selections, argument checks, retry checks and empty alternate-thread probes. Five successful searches, three clarifications and three expected failures. Total measured turn time 166.14 ms including 111.04 ms for injected timeouts. Setup excluded. Single offline run only.

| Script | Steps by turn | Calls by turn | Total retries |
| --- | --- | --- | --- |
| Complete | 6 | 1 | 0 |
| Missing date | 3 | 0 | 0 |
| Corrected date | 6, 6 | 1, 1 | 0 |
| Invalid date | 1 | 0 | 0 |
| Timeout | 7 | 2 | 1 |
| Looping model | 3 | 0 | 0 |
| Conversation | 3, 3, 6, 6 | 0, 0, 1, 1 | 0 |

The baseline measures deterministic contracts only. No inference about live model quality or voice latency is warranted. Real identity, retention, durable recovery and provider integration remain open. Stop before Phase 2.

## Phase 2 evidence

Pre-change pytest passed 34 tests. The original scenario runner reproduced 11 turns, 50 steps, 7 attempts, 70 correct slot values and 168.29 ms in this run. Existing seven-node graph retained. Repository remains an uncommitted working tree. The supplied request ended mid-criterion after mentioning both retrieval paths. Both were exercised.

Docker Desktop was started. The initial image download stalled, so the services use the cached pgvector image pinned by digest. The stale download client was stopped. Development and isolated test services passed health checks. Local .env is ignored. The migration ran against both databases. The development CLI smoke test created synthetic history under verify_phase2 and removed its departure preference.

Verification commands are in the [README](../README.md). RECALL_DB_TEST=1 pytest -q passed 51 tests including PostgreSQL, with no skips. Ruff formatting, lint, strict mypy and Phase 1 replay were checked locally. The ordinary CI path excludes the opt-in database test. See [memory results](MEMORY_EVALUATION.md) for both 11-case splits and the consolidation probe. Synthetic embeddings only. No production authentication, retention policy, durable graph recovery or voice. Phase 3 requires approval.

## Phase 3 preflight

The original 51 tests passed with RECALL_DB_TEST=1 including PostgreSQL rollback, concurrency and process restart. Phase 1 matched the stored 11 turns and both Phase 2 splits matched their metric counts (timings excluded). Added a passing direct procedure-store and bounded evidence regression covering supersession, deletion and foreign users. Reviewed all visible Phase 2 requirements against BUILD_PHASES.md. Both retrieval paths have coverage. The truncated ending cannot be reconstructed. Hash embeddings, narrow English patterns, application-level isolation and retained tombstones remain limitations. Reviewed the untracked inventory and ignored local environment and caches. Compose uses a named volume outside Git.

## Phase 3 evidence

Baseline 562094f. Added a durable reservation graph, owner registry, advisory locking, exact approval binding, async PostgreSQL checkpoints, external simulation and recovery commands. See [implementation](PHASE3_IMPLEMENTATION.md), [failure evidence](FAILURE_MATRIX.md) and [measurements](PHASE3_EVALUATION.md).

During verification, multi-statement setup needed prepare=False, and nested runtime and pipeline conflicts required a separate search context and saver connection. A repeat run exposed a fixed delayed-receipt fixture reference (one failure, 79 passes). The fixture now uses a workflow-specific reference. The full RECALL_DB_TEST=1 pytest -q rerun passed 80 tests with zero skips, followed by a second passing delayed-receipt test on the same database. The CLI PostgreSQL task-list smoke test passed. The 16-case evaluation matched every expected outcome including all seven abrupt exits. Ruff format, lint, strict mypy and earlier phase evaluation replays were verified locally. No remote CI run. No real booking, caller authentication, voice, distributed failover or production reliability guarantee. Explicit approval is required for Phase 4.

## Phase 4 evidence

Preflight 59da09c was clean. All 80 PostgreSQL tests passed. No LiveKit, Sarvam or hosted model credentials were configured. The native Python environment resolves the Intel wheel failure. The React build warns about a large bundle. The Swift helper uses dynamic schemas after the installed compiler lacked the Generable macro plugin. Local inference required native service access. See [voice evaluation](VOICE_EVALUATION.md) for earlier model failures, recognition errors and unavailable live tests.

RECALL_DB_TEST=1 pytest -q passed 99 tests in 15.45 s with zero skips. Phase 1, memory, durability and voice runners reproduced deterministic scores. Ruff format, lint, strict mypy, TypeScript, Vite build, Chromium text smoke and local token checks passed. No remote CI claim. See [README](../README.md) for commands. The [latency study](VOICE_LATENCY.md) does not establish a live latency target.

During the documentation pass the working tree moved to 0463e44, which already included the voice implementation and tracked origin/main. That commit and remote were preserved. No push was performed by the agent. Real-room testing, consented acoustic data, provider failures in live calls and authentication remain open. Stop before Phase 5.

## Phase 5 · comparative evaluation

Started clean at cc1efae on main with origin preserved. The [preflight](PHASE5_PREFLIGHT.md) records the stopped Docker daemon, connection failures, successful 99-test rerun and agreement with Phase 1–4 results. Inspected the installed LangGraph 1.3.6 persistence behavior and prior artifacts. LiveKit, Sarvam and hosted LLM settings absent. [Protocol](EXPERIMENT_PROTOCOL.md) and v1 digest recorded before held-out evaluation.

Ran the [replication commands](PHASE5_IMPLEMENTATION.md) with outputs under eval/runs. Development initially dropped call IDs and raised KeyError. Fixed before held-out use and reran 32 development trials. E6 first attempted recover without an explicit workflow ID and failed closed. Changed to the owner-scoped single-workflow resume path before collecting the 21 rows. E1 deterministic rerun matched all 144 case-arm outcomes, IDs, slots, selection, argument checks and failures. A completed --resume left 144 rows. E3, E4 and E5 plus E1 rules and Apple gave 1088 rows. E2 and E8 are overlapping slices. python -m eval.report regenerated the [summary](../eval/runs/summary.json). E4 expanded wrong-ID diagnostic corrected in aggregation while preserving raw flags. See [report](RESEARCH_REPORT.md) for negative results and [failure analysis](FAILURE_ANALYSIS.md).

RECALL_DB_TEST=1 pytest -q passed 109 tests in 17.14 s without skips. Earlier development Ruff findings and mypy narrowing errors were fixed. ruff format --check . passed 70 files, ruff check . passed, mypy src tests eval passed 40 files. npm run build --prefix web passed TypeScript and Vite, with warnings for the LiveKit and lazy research chunks. CHROMIUM set to local headless Chromium, npm test --prefix web passed recorded study navigation, trace inspection, text correction and disconnect against a temporary loopback server. No remote CI run. Local relative links and whitespace checked. No new diagrams. Cloud microphone, ASR, TTS, client timing and cross-call verification remain open. No push.
