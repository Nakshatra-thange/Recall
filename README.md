# RECALL

RECALL measures what cross-call memory costs in latency, context and wrong personalization. A React console and LiveKit worker connect to a LangGraph travel agent with persistent memory and approval-gated simulated reservations. It explores how to keep a conversation consistent when a caller gives partial instructions or changes a request. All prices and availability are simulated. No real booking or payment is supported. LiveKit Cloud and Sarvam remain unverified.

## What the evaluation found

Across 36 held-out synthetic stories, hybrid and chronological history each passed 32 deterministic tasks. Hybrid averaged 38.33 versus 144.39 MiniLM evidence tokens. With an Apple guided citation reader the scores were 66/108 and 36/108, including three greedy repetitions. That reader never chose abstention. The ledger avoided two repeat dispatches on simulated restart. No cloud voice latency was measured.

The implementation demonstrates StateGraph routing, parallel supersteps and reducers, bounded ToolNode calls, Runtime context, stores, thread checkpoints, interrupt and Command resume, state history, retries and reconciliation. See the [research report](docs/RESEARCH_REPORT.md), [interview guide](docs/INTERVIEW_GUIDE.md) and [frozen dataset](docs/DATASET_CARD.md).

## Run from the repository root

Use Python 3.11+ and uv. The first sync downloads dependencies. After setup the agent and tests work offline with no keys.

```sh
UV_PROJECT_ENVIRONMENT=.voice-venv uv sync --locked --python 3.12 --managed-python
source .voice-venv/bin/activate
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

## Phase 4 voice and text console

Use Node 22.12+ and a native Python 3.12. The earlier Intel Python on this Apple Silicon Mac lacks a compatible ONNX Runtime wheel. Use the native environment above. After starting the databases and exporting .env, build the React console once.

```sh
npm ci --prefix web
npm run build --prefix web
python -m uvicorn recall.voice.server:app --host 127.0.0.1 --port 8090
```

Open [the local console](http://127.0.0.1:8090) and select Connect. Text works without speech credentials. The server uses one synthetic account from RECALL_DEV_USER. With no POSTGRES_PASSWORD, text uses session-local memory and durable requests are unavailable. Use the console on loopback only.

For LiveKit, set LIVEKIT_URL, LIVEKIT_API_KEY, LIVEKIT_API_SECRET and SARVAM_API_KEY privately in .env. Specify RECALL_STT_MODEL and RECALL_TTS_MODEL using the examples in .env.example. Restart the server after changes. In another terminal run the worker with the same environment.

```sh
source .voice-venv/bin/activate
export PYTHONPATH=src
set -a
source .env
set +a
python -m recall.voice.worker dev
```

Select Enable microphone and grant browser permission. Default endpointing uses Silero. RECALL_TURN=multilingual requires the LiveKit detector weights already provisioned. For independent spoken approval verification set RECALL_CONFIRM_MODEL to an existing local faster-whisper model directory. Without that verifier use the typed confirmation. This room path has not been tested with cloud credentials.

### Demonstrations

1. Say or type “I usually travel from Pune and prefer evening flights.” Disconnect, reconnect and ask “Find me a flight to Bangalore tomorrow.” Inspect retrieved evidence. Try “This time I need a morning flight” and then “From now on, I prefer morning flights.”
2. Start “Reserve a flight from Pune to Goa tomorrow” and “Select first”. Review the simulated terms. Disconnect and reconnect before the five-minute deadline. Say “Continue” to review the pending proposal. After it finishes, use the approval control or “I approve this simulated reservation.” Ambiguous speech must not execute a reservation.
3. During an ordinary search response, change destination with “Change destination to Mumbai.” The browser shows conversation, travel state, memory, workflow, latency and trace panels. Text before joining a room and the worker have separate conversation threads.

### Reproduce checks

```sh
export PYTHONPATH=src:.
RECALL_DB_TEST=1 pytest -q
RECALL_DB_TEST=1 python eval/voice.py
ruff format --check .
ruff check .
mypy src tests eval
```

With the web server running and CHROMIUM set to an installed Chromium executable, use npm test --prefix web. The smoke test uses text. For the optional Apple model on a compatible Mac with Apple Intelligence available, build the helper below. Export RECALL_APPLE_BIN in the console or worker shell only when intentionally using this provider.

```sh
swiftc -parse-as-library tools/RecallModel.swift -o /tmp/recall-model
RECALL_APPLE_BIN=/tmp/recall-model python eval/llm_dev.py
```

An alternative is RECALL_LLM_URL pointing to an OpenAI-compatible chat completions endpoint, RECALL_LLM_MODEL and optional RECALL_LLM_KEY. Never set these for ordinary regression tests. A real endpoint can transmit text externally and incur costs.

Optional local provider checks require existing Hugging Face snapshots of Systran/faster-whisper-base and sentence-transformers/all-MiniLM-L6-v2. The speech script also uses macOS say and afconvert. The embedding extra installs CPU inference libraries. No pretrained model weights are downloaded by these checks.

```sh
export HF_HUB_OFFLINE=1
python eval/speech.py /tmp/recall-voice-demo
UV_PROJECT_ENVIRONMENT=.voice-venv uv sync --locked --extra local-embeddings
python eval/local_models.py
```

For persistent real embeddings, separately provide a compatible /embed endpoint on 127.0.0.1:8080. Configure RECALL_EMBED_ID with its model and revision. With writes paused, run python -m recall.memory.reindex --user demo for each authorized synthetic user whose existing vectors should switch. The default uses synthetic embeddings.

Read the [implementation](docs/PHASE4_IMPLEMENTATION.md), [voice walkthrough](docs/VOICE_INTEGRATION_UNDER_THE_HOOD.md), [cancellation design](docs/INTERRUPTION_AND_CANCELLATION.md), [latency report](docs/VOICE_LATENCY.md) and [evaluation](docs/VOICE_EVALUATION.md).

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

Phase 5 local results are available in the [research report](docs/RESEARCH_REPORT.md). Read the [architecture](docs/ARCHITECTURE.md), [research](docs/RESEARCH.md), [evaluation plan](docs/EVALUATION.md), [gates](docs/BUILD_PHASES.md) and [engineering rules](AGENTS.md).

## Reproduce Phase 5

Run python -m eval.report to regenerate aggregates from the checked-in trials. Build and start the web console as above, expand **Research evaluation**, select a study and inspect a trial. This recorded view needs no cloud credentials. To rerun a paired comparison after preparing the cached MiniLM snapshot and local-embeddings environment, use the following commands.

```sh
export PYTHONPATH="$PWD/src:$PWD" HF_HUB_OFFLINE=1
python -m eval.study /tmp/recall-repeat/E1 --experiment E1
python -m eval.report /tmp/recall-repeat
```

See [all reproduction commands](docs/PHASE5_IMPLEMENTATION.md), [protocol](docs/EXPERIMENT_PROTOCOL.md), [baselines](docs/BASELINES.md), [ablations](docs/ABLATION_STUDY.md), [failures](docs/FAILURE_ANALYSIS.md) and [verification](docs/PROGRESS.md). The environment, procedures and simulated provider assumptions constrain the results. No production reliability claim.
