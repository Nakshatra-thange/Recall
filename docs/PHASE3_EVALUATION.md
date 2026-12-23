# Durable execution evaluation v1

From the configured shell in the [README](../README.md), run the following against the isolated test container.

```sh
RECALL_DB_TEST=1 pytest -q
RECALL_DB_TEST=1 python eval/durable.py > eval/durable-results.json
ruff format --check .
ruff check .
mypy src tests eval
```

The [dataset](../eval/durable-v1.json) specifies a relative-date search, nine provider or approval outcomes and seven process exits. Each case gets a new owner and workflow. [Evaluator](../eval/durable.py) compares registry version head and status with graph state, checks receipts and rejected foreign actions, and emits [raw results](../eval/durable-results.json). The test database runs PostgreSQL 17 with the official asynchronous saver, local Python 3.12, deterministic travel tools and a separate database connection for simulated provider commits. Evaluation uses RAM for personalization. Another test checks PostgreSQL memory continuity. A worker process creates the success interrupt before exit. Seven other child processes exit abruptly. New service instances use new session IDs.

## Observations

| Check | Count |
| --- | ---: |
| Expected outcomes | 16/16 |
| Completed across all scenarios | 11/16 |
| Completion where expected | 11/11 |
| Same authorized workflow and interrupt in a new session | 16/16 |
| Abrupt exit recoveries | 7/7 |
| Duplicate committed effects | 0/16 |
| Foreign attempts rejected, no ledger row | 16/16 |
| Unauthorized executions | 0/16 |
| Expired or replaced approvals blocked | 2/2 |
| Verified receipt reconciliations | 3/3 |
| Correct unresolved hold | 1/1 |
| Registry and latest checkpoint consistent at measurement | 16/16 |

The five non-completions are expiry, replacement quote, inventory withdrawal, permanent refusal and unresolved dispatch. The replacement quote requires another explicit decision. The unresolved case has no visible provider receipt. The hold is intentional.

| Measurement | Samples | Mean | Median |
| --- | ---: | ---: | ---: |
| Saver aput, ms | 121 | 1.647 | 1.085 |
| Saver aget_tuple, ms | 158 | 1.846 | 1.351 |
| Resume or recover service call, ms | 24 | 42.336 | 37.362 |
| Extra started outer nodes versus five-node clean path | 7 | 0.714 | 1 |
| Outer nodes in recovery invocation | 7 | 0.857 | 1 |

Saver timings include serialization and local SQL, exclude tool execution, and do not separately count pending-write persistence. Service times include connection establishment, locks and graph reconstruction. Subprocess startup and measurements inside killed workers are excluded from timing samples. Persistent start events count even unfinished nodes. The clean approval node starts twice due to interrupt replay. Five crash cases restarted one additional execute node each. No duplicate provider receipt was observed.

The integration suite also races independent approvals, conflicting edits, cancellation and resume, exercises defensive rejection of wrong IDs and stale versions, checks read-only forks, and injects a delayed receipt. The [failure matrix](FAILURE_MATRIX.md) gives expected and observed behavior. This is a single local run with very small denominators and simulation-specific guarantees. It measures neither network partitions nor provider reliability. The CI workflow skips database scenarios unless the dedicated test environment is enabled.
