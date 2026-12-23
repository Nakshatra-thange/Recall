# RECALL

Phase 2 adds persistent memory to the offline text travel agent. It explores how to keep a conversation consistent when a caller gives partial instructions or changes a request. All prices and availability are simulated. There is no booking, payment, durable workflow recovery or voice service.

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

Without RECALL_DB_TEST the database integration case is explicitly skipped. See [memory implementation](docs/PHASE2_IMPLEMENTATION.md), [walkthrough](docs/MEMORY_UNDER_THE_HOOD.md), [schema](docs/MEMORY_SCHEMA.md) and [evaluation](docs/MEMORY_EVALUATION.md).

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

A compiled LangGraph workflow merges validated slot changes, asks for missing information and dispatches read-only ToolNode calls. Process-local checkpoints distinguish users and threads. Restarting clears workflow state. PostgreSQL memories survive independently. See the [implementation](docs/PHASE1_IMPLEMENTATION.md), [execution guide](docs/LANGGRAPH_UNDER_THE_HOOD.md) and [progress](docs/PROGRESS.md).

Later phases propose durable recovery, LiveKit voice and controlled experiments. Read the [architecture](docs/ARCHITECTURE.md), [research](docs/RESEARCH.md), [evaluation plan](docs/EVALUATION.md), [gates](docs/BUILD_PHASES.md) and [engineering rules](AGENTS.md).
