# Phase 3 implementation

The durable workflow is an explicit opt-in path in the PostgreSQL CLI. Ordinary text turns retain the Phase 1 thread saver and Phase 2 memory behavior. Only /reserve starts a durable business task. No real reservation, payment or provider cancellation exists.

## Execution graph

```mermaid
flowchart TD
    START -->|create or edit| search
    search --> END
    START -->|select| quote
    quote -->|available| approval
    quote -->|unavailable| END
    approval -->|interrupt| pause[Wait for owner decision]
    pause -->|Command resume| approval
    approval -->|modify| quote
    approval -->|edit| search
    approval -->|approved| execute
    approval -->|reject, cancel or expired| END
    execute -->|new terms| quote
    execute -->|receipt, failure or hold| END
    START -->|cancel open task| cancel
    cancel --> END
    START -->|recover uncertain dispatch| reconcile
    reconcile --> END
```

Pause is a runtime suspension inside approval, not an additional graph node. The six registered nodes are in [graph.py](../src/recall/durable/graph.py). Search runs the existing travel graph as an isolated child task with a validated Trip seed, its own checkpointer and memory runtime. This prevents propagation of the parent thread and store. The outer graph retains trip, search options, selected index, approval, decision, routing, status and reference. It checkpoints the child result, not every inner search step. A replay may repeat a search and episode write. It cannot reserve through the search interface.

## Registry and state machine

[Service.call](../src/recall/durable/service.py) validates owner and operation, resolves the stored thread, checks the expected version if supplied and compares the checkpoint head with the registry before mutations. ALLOWED enumerates caller transitions. A user owns multiple workflow IDs. Each maps to one independent thread. A session identifies one CLI process or trusted API interaction. A request identifies one service invocation. An action identifies one ledger intent.

| State | Permitted progress |
| --- | --- |
| CREATED | Start search or reconstruct from saved input after early process loss |
| COLLECTING_INFORMATION | Edit missing fields, search again or cancel |
| AWAITING_SELECTION | Select a numbered result, edit or cancel |
| AWAITING_APPROVAL | Approve or reject the specific ID, change selection, edit or cancel |
| EXECUTING | Internal checkpoint after authorization. Recheck terms and run or reconcile the action |
| RECONCILING | Explicit receipt lookup. Hold if unavailable, complete if verified |
| COMPLETED, FAILED, EXPIRED, CANCELLED | Inspect only. Start a new workflow for another attempt |

The registry is a projection at invocation boundaries. The graph can advance while the registry still shows the prior state. A task read shows checkpoint state. Resume or recover finishes pending nodes and updates the projection. An outstanding interrupt is presented to the caller. Workflow discovery returns a list when more than one task is open. No memory similarity query decides which task to execute.

## Approval, concurrency and effects

A five-minute proposal displays a simulated operation, exact trip, departure, itinerary, quantity, total INR, availability, workflow ID, approval ID, deadline and canonical SHA-256 fingerprint. An unspecified count is explicitly quoted as one passenger. The decision requires the owner, matching approval ID, current checkpoint and allowed status. Execution verifies the persisted fingerprint, decision, expiry, travel date and simulated inventory again. Price changes require a fresh ID. Unavailability blocks dispatch. Expiry is evaluated on attempted execution. No background scheduler is used.

The [migration](../migrations/002_workflows.sql) separates registry, actions, events, simulated inventory and simulated receipts from the memory table and saver-managed tables. A session advisory lock per workflow serializes cooperating callers. Transactions are short autocommitted statements. The lock spans the invocation without holding a transaction across search or provider calls. The saver uses another connection to avoid overlapping psycopg pipelines. Registry updates check the previous version. Session termination releases the lock. No distributed fencing protects against infrastructure partitions or rogue writers. Callers omitting a version receive serialized edits in arrival order.

One workflow permits one logical reservation. The action key is derived from workflow, approval and fingerprint. A conditional READY to SENT update claims dispatch and increments attempts. The provider inserts a unique receipt on a separate connection. Repeated keys reuse the existing receipt. A matching fingerprint is required. SENT without a verified outcome stays on hold. Recovery never blindly retries it. A known pre-effect failure permits a second attempt after absence verification. Permanent refusal fails. An unexpired READY record can still dispatch. Changed or expired terms on a previously reserved READY row fail closed. The workflow must then be restarted.

Graph recursion is limited to 12, service calls to 30 seconds, SQL to 5 seconds and connections to 3 seconds. LangGraph RetryPolicy retries a quote timeout once. Authorization failures do not retry. The simulated timeout scenarios are deterministic boundary injections, not network benchmarks.

## Boundaries

The [FastAPI router](../src/recall/durable/api.py) requires trusted middleware to set request.state.user_id and session_id. It has no standalone authentication service. The local CLI allows synthetic identity switching. Application checks do not establish production tenant security. Stored inputs, checkpoints and task history require a future retention policy. The simulation shares the same PostgreSQL server with the application. Real providers would need equivalent idempotency, lookup and reconciliation guarantees. No exactly-once claim follows from checkpointing.

See the [walkthrough](DURABLE_EXECUTION_UNDER_THE_HOOD.md), [failure matrix](FAILURE_MATRIX.md) and [evaluation](PHASE3_EVALUATION.md).
