# Implementation plan

All paths and gates are proposals. Each phase requires explicit approval to start and the previous phase to have exited. Every exit also requires relevant Pytest suites, Ruff formatting and lint, mypy, documented measurements and limitations, an updated [tracker](PROGRESS.md) and a stop for review. A failed check keeps the gate open.

## Phase 1 — Stateful LangGraph foundations

**Objective and concepts.** Complete a read-only text travel search. Learn StateGraph, typed updates, reducers, conditional edges, ToolNode and state inspection.

**Dependencies and tasks.** Establish Python 3.11+, LangGraph, validated schemas, Pytest, Ruff, mypy and offline GitHub Actions. Build a text driver, deterministic model and mock search. Collect origin, destination and departure date. Correct slots, invalidate stale results and bound each invocation. Use process-local thread state for learning. No booking route.

**Proposed files.** pyproject.toml, .env.example, src/recall/{cli,state,graph,providers}.py, src/recall/travel/search.py, tests/test_graph.py, .github/workflows/ci.yml.

**Tests and acceptance.** Replay complete, missing-date, corrected-date, invalid-date, timeout and looping-model scripts. All six must reach expected states within 12 graph steps and at most two search attempts per turn. Invalid or incomplete slots cause zero calls. Verify two threads never share slots.

**Exit.** Save a redacted correction trace and actual counters for all scripts. Demonstrate state inspection and deterministic replay.

## Phase 2 — Persistent memory architecture

**Objective and concepts.** Recall scoped evidence across threads. Learn store namespaces, context budgets, independent parallel reads and deterministic merges.

**Dependencies and tasks.** Add PostgreSQL via Compose, migrations and a fake embedding provider. Implement extraction, storage, update, conflict resolution, deduplication, retrieval, ranking, consolidation and deletion. Separate facts, episodes and reviewed procedures. Start with exact lookup.

**Proposed files.** compose.yaml, migrations/001_memory.sql, src/recall/memory/{service,store,policy,context}.py, tests/test_memory.py, eval/facts.jsonl.

**Tests and acceptance.** Cover permanent correction, one-trip override, late event, duplicate event, deletion, injected instructions, procedure version and foreign owner. All eight fixtures must match expected evidence and active versions after reconnect. Zero foreign reads or context overruns.

**Exit.** Record extraction and retrieval counts, token usage and latency with and without consolidation. Document any loss of evidence.

## Phase 3 — Durable execution and recovery

**Objective and concepts.** Resume authorized work across sessions. Learn PostgreSQL checkpointers, interrupts, Command, RetryPolicy and subgraph boundaries for private search state.

**Dependencies and tasks.** Add compatible PostgreSQL saver, FastAPI, mock mutation provider and migration. Implement ownership resolution, fenced workflow claims, expiring approval, action reservations and reconciliation.

**Proposed files.** src/recall/{api,recovery,approval,ledger}.py, migrations/002_workflows.sql, tests/test_recovery.py.

**Tests and acceptance.** Kill workers before dispatch, after provider success and after receipt persistence. Race two resumes. Test denial, stale approval, changed price, foreign caller and unknown outcome. Require one committed effect per successfully authorized intent, zero unauthorized effects and no redispatch of unresolved actions.

**Exit.** Show restart traces tying checkpoints to receipts and demonstrate safe manual review when reconciliation fails.

## Phase 4 — Real-time voice integration

**Objective and concepts.** Stream responses across calls while separating conversational cancellation from workflow suspension.

**Dependencies and tasks.** Integrate LiveKit Agents, fake ASR and TTS, OpenTelemetry and ephemeral Redis signals. Propagate call and generation IDs. Cancel stale speech and preserve action tracking.

**Proposed files.** src/recall/voice/{worker,adapters,playback}.py, src/recall/tracing.py, tests/test_voice.py.

**Tests and acceptance.** Replay clean, interrupted, disconnected, resumed and Redis-unavailable calls. Require zero obsolete chunks accepted after cancellation, unchanged pending approval on barge-in and complete timing spans for each successful turn.

**Exit.** Publish replay latency distributions, cancellations and missing audio counts. Identify simulated stages and distinguish them from live measurements.

## Phase 5 — Evaluation and research

**Objective and concepts.** Measure memory quality, reliability and cost using paired comparisons, ablations and uncertainty estimates.

**Dependencies and tasks.** Add pgvector, freeze providers and datasets, implement A–D and run the [protocol](EVALUATION.md). Audit failures and distinguish recovery effects from retrieval effects.

**Proposed files.** eval/{cases.jsonl,run.py,metrics.py,manifest.json}, tests/test_metrics.py, reports/results.md.

**Tests and acceptance.** Verify scorers against hand-counted fixtures including empty sets and timeouts. Require identical case IDs across arms, every attempted run accounted for and matching deterministic scores on rerun. Report intervals or justify unavailable estimates.

**Exit.** Deliver reproducible manifests, results, limitations and representative failures even if no hypothesis is supported. Stop for final review.
