# RECALL

Phase 3 adds durable, approval-gated simulated reservations to the offline text travel agent. It explores how to keep a conversation consistent when a caller gives partial instructions or changes a request. All prices and availability are simulated. No real booking, payment or voice service is connected.

## Run from the repository root

Use Python 3.11+ and uv. The first sync downloads dependencies. After setup the agent and tests work offline with no keys.

```sh
uv sync --locked --python 3.12
source .venv/bin/activate
export PYTHONPATH=src
python -m recall.cli
```

Use /new to start a thread, /use main to return, /use NAME to open a named thread, /state for the latest snapshot, /trace for the latest turn, /debug to toggle JSON events, /reset to delete the current thread and /quit to exit. Local state inspection includes your messages. Use synthetic data. Set RECALL_TIMEZONE in the shell before starting to override Asia/Kolkata.

```sh
python -m recall.cli --debug
python -m recall.cli --demo conversation --debug
python -m recall.cli --demo all
python -m recall.scenarios
ruff format --check .
ruff check .
mypy src tests
pytest -q
```

Other demo names are complete, missing-date, corrected-date, invalid-date, timeout and looping-model. Add --debug to stream graph events. The evaluation command emits one JSON record per turn and fails on unexpected outcomes.

## Phase 2 memory

The interactive CLI defaults to process-local memory. The original --demo scripts still use the Phase 1 graph alone. For persistent memory start Docker Desktop and run the following with the environment above. On a fresh checkout generate a local password once. Keep the same password for the lifetime of the development volume.

```sh
test -f .env || (umask 077 && python -c 'import secrets;print("POSTGRES_PASSWORD="+secrets.token_hex(24))' > .env)
set -a
source .env
set +a
docker compose up -d --wait
python -m recall.cli --postgres
```

The first connection applies migrations/001.sql. Verify with docker compose ps. Use docker compose stop to stop both services. Development data remains in its volume. The temporary test service loses its contents when stopped. The application connects on loopback only. The local database role is for development.

Try this in the persistent CLI, then restart it and repeat /user demo and /memory semantic.

```text
/user demo
I usually prefer evening flights.
/new
flight from Pune to Bangalore tomorrow
/context
/memory episodic
/new
Find something similar to my previous Bangalore trip.
/retrieve Bangalore
From now on, I prefer morning flights.
/memory semantic
/forget departure
/memory
/consolidate
```

Development commands expose synthetic records. /user ID changes identity without authentication. /context shows the last assembled context, /retrieve QUERY ranks episodes, /forget KEY accepts origin, departure, airline, seat, budget or mode. /consolidate removes duplicate episode summaries within a thread. /reset affects the thread only. Use synthetic data.

```sh
RECALL_DB_TEST=1 pytest -q
python -m recall.evaluate_memory dev
python -m recall.evaluate_memory heldout
python eval/consolidation.py
```

Without RECALL_DB_TEST the database integration cases are explicitly skipped. See [memory implementation](docs/PHASE2_IMPLEMENTATION.md), [walkthrough](docs/MEMORY_UNDER_THE_HOOD.md), [schema](docs/MEMORY_SCHEMA.md) and [evaluation](docs/MEMORY_EVALUATION.md).

## Phase 3 durable simulations

Start the PostgreSQL CLI using the setup above. It initializes workflow tables and the official PostgreSQL checkpointer. Regular chat stays process-local. Reservation commands use durable workflow IDs. The CLI is a development console with synthetic identities.

Session A, using a fresh synthetic user, can start with the following commands.

```text
/user demo3
/reserve flight to Goa
/tasks
/edit WORKFLOW_ID from Pune tomorrow
/select WORKFLOW_ID 1
/quit
```

Replace WORKFLOW_ID with the returned ID. Relaunch python -m recall.cli --postgres in the same configured shell. Review the exact proposal before approving it.

```text
/user demo3
/resume
/task WORKFLOW_ID
/approve WORKFLOW_ID APPROVAL_ID
/actions WORKFLOW_ID
/events WORKFLOW_ID
/checkpoints WORKFLOW_ID
```

With several open tasks, use /resume WORKFLOW_ID. The plain input “continue my previous task” also requests discovery. Use /modify WORKFLOW_ID 2 to replace a selection, /reject WORKFLOW_ID APPROVAL_ID to decline, /cancel WORKFLOW_ID before execution or /recover WORKFLOW_ID after a crash. Use /inspect WORKFLOW_ID CHECKPOINT_ID for a snapshot and /fork WORKFLOW_ID CHECKPOINT_ID for an isolated read-only search. Expired tasks require a new workflow. /reset clears chat state only.

```sh
RECALL_DB_TEST=1 pytest -q
RECALL_DB_TEST=1 python eval/durable.py
```

The evaluation writes two synthetic traces under docs and prints JSON. It intentionally terminates child interpreters against recall_test. See [implementation](docs/PHASE3_IMPLEMENTATION.md), [execution walkthrough](docs/DURABLE_EXECUTION_UNDER_THE_HOOD.md), [failure matrix](docs/FAILURE_MATRIX.md) and [measurement report](docs/PHASE3_EVALUATION.md).

## Fixed-clock demo

```text
> Find me a flight to Bangalore.
Where will you be travelling from?
> Pune.
What date would you like to travel?
> Tomorrow.
Simulated Pune to Bangalore 2026-12-25: F1 morning INR 3100 available; F2 evening INR 3200 available
> Actually, make it Mumbai instead of Pune.
Simulated Mumbai to Bangalore 2026-12-25: F1 morning INR 3100 available; F2 evening INR 3200 available
```

Try “budget 3150”, “clear budget”, “evening”, “2 passengers”, “train”, “details second”, “availability first” or “new flight to Goa”. Use from/to, today, tomorrow or YYYY-MM-DD. Supported cities are Pune, Mumbai, Bangalore, Delhi, Goa, Chennai, Hyderabad, Kolkata and Jaipur. The parser uses fixed English patterns and can miss or misread other phrasing. Sample fares are per person and depend on mode and option only.

## Design and roadmap

A compiled LangGraph workflow merges validated slot changes, asks for missing information and dispatches read-only ToolNode calls. Process-local checkpoints distinguish users and threads. Restarting clears ordinary chat state. Explicit reservation workflows use PostgreSQL. PostgreSQL memories survive independently. See the [implementation](docs/PHASE1_IMPLEMENTATION.md), [execution guide](docs/LANGGRAPH_UNDER_THE_HOOD.md) and [progress](docs/PROGRESS.md).

Later phases propose LiveKit voice and controlled experiments. Read the [architecture](docs/ARCHITECTURE.md), [research](docs/RESEARCH.md), [evaluation plan](docs/EVALUATION.md), [gates](docs/BUILD_PHASES.md) and [engineering rules](AGENTS.md).
