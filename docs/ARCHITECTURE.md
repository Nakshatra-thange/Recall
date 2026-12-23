# Proposed architecture

The diagrams describe the target system. [Phase 1](PHASE1_IMPLEMENTATION.md) implements only local text, scoped in-memory checkpoints and read-only mock tools. The CLI invokes the graph directly. Combining interpretation and patch extraction avoids two model decisions. Explicit review edges expose retry counts and keep the attempt budget in one place. Local checkpoints simplify offline tests at the cost of restart recovery. [Phase 2](PHASE2_IMPLEMENTATION.md) adds PostgreSQL and pgvector for user memories and a LangGraph Store for reviewed procedures. A parallel retrieval graph runs before the original travel graph. Application code enforces user scope and a single repository owns each record. Exact vector scans avoid index maintenance on small fixtures. [Phase 3](PHASE3_IMPLEMENTATION.md) adds AsyncPostgresSaver for explicit reservation workflows, a workflow registry, approval interrupts, a ledger and simulated provider receipts. The FastAPI router requires external identity middleware. Session advisory locks with version checks replace leases for this single-server demonstration. They avoid lease renewal but lack distributed fencing. The [Phase 4 voice layer](PHASE4_IMPLEMENTATION.md) uses a LiveKit worker, a React console and a session bridge to the same graph and durable service. It uses finalized turns instead of speculative calls to protect approval boundaries. Streaming supports responsive playback, while generated claims wait for verification. Authentication, Redis and real travel services remain planned. Live cloud speech is unverified. The full target entity model below differs from the [current migration](MEMORY_SCHEMA.md).

## Components

```mermaid
flowchart LR
  Caller --> Voice[LiveKit Agents]
  Voice -->|Final text and call ID| API[FastAPI identity gateway]
  Text[Text client] --> API
  API --> Graph[LangGraph workflow]
  Graph -->|Response stream| Voice
  Graph --> Memory[Memory service]
  Graph --> Tools[Validated travel adapter]
  Tools --> Mock[Mock provider]
  Graph --> DB[(PostgreSQL checkpoints and ledger)]
  Tools --> DB
  Memory --> DB
  Memory --> Index[(Optional pgvector index in PostgreSQL)]
  API --> Cache[(Redis ephemeral session signals)]
  Graph --> Trace[OpenTelemetry]
  Voice --> Trace
```

LiveKit owns transport, voice activity detection, ASR, endpointing, TTS and playback. Each utterance gets a generation ID. On barge-in stop playback, signal cancellation and discard obsolete chunks at the sink. Reconcile any outstanding action even if its response was cancelled. A human approval pause persists independently of audio. Speak only validated results and never announce success before a receipt.

## State and routing

```mermaid
stateDiagram-v2
  [*] --> Resolve
  Resolve --> Retrieve
  Retrieve --> Interpret
  Interpret --> Clarify: missing or conflicting slots
  Clarify --> [*]
  Interpret --> Search: valid query
  Search --> Interpret: recoverable error within budget
  Search --> Respond: options
  Interpret --> Approve: specific proposed action
  Approve --> Respond: denied or expired
  Approve --> Execute: valid approval
  Execute --> Reconcile: unknown outcome
  Reconcile --> Respond
  Execute --> Respond: receipt
  Interpret --> Respond: answer or budget exhausted
  Search --> Respond: terminal failure
  Respond --> [*]
```

End denotes turn completion. Clarification waits for a new input. Approval suspends inside its node. Typed state holds bounded messages, task and revision, validated slots with sources, missing fields, result references, pending action, counters and status. Use a message reducer for updates by ID and single-writer replacement for slots. Corrections invalidate dependent results and approvals. Keep credentials and provider clients outside state.

### Official Python API design references

- Use [StateGraph, reducers and conditional edges](https://docs.langchain.com/oss/python/langgraph/graph-api) for routing and [ToolNode](https://docs.langchain.com/oss/python/langchain/tools) for validated searches. Permit parallel independent reads only with deterministic merges. Isolate multi-step travel search in a [subgraph](https://docs.langchain.com/oss/python/langgraph/use-subgraphs) when it needs private state.
- Use [persistence](https://docs.langchain.com/oss/python/langgraph/persistence) for thread checkpoints, get_state inspection and namespaced stores across threads. Use [interrupt and Command](https://docs.langchain.com/oss/python/langgraph/interrupts) to resume on the same thread. The node restarts, so keep work before interrupt replay-safe.
- Apply [RetryPolicy](https://docs.langchain.com/oss/python/langgraph/fault-tolerance) to transient reads within a deadline. Use [streaming](https://docs.langchain.com/oss/python/langgraph/streaming) for progress and response chunks. Recheck pinned versions and event formats at implementation.

## Memory service

### Write

```mermaid
sequenceDiagram
  participant G as Graph
  participant M as Memory service
  participant D as PostgreSQL
  G->>M: Extract candidates from authorized event
  M->>M: Validate source, scope and retention
  alt Temporary request
    M-->>G: Return workflow override only
  else Permitted durable evidence
    M->>D: Lock owner and key, deduplicate event
    D-->>M: Current version
    M->>M: Resolve conflict or flag uncertainty
    M->>D: Commit episode and accepted changes atomically
    D-->>M: Version and source IDs
    M-->>G: Accepted IDs or clarification
  end
```

Explicit persistent corrections close prior validity intervals. Ambiguous evidence leaves the current fact unchanged. Resolve by event time and version to prevent late writes reverting a correction. Consolidate related episodes asynchronously with source links. Rebuild derived summaries and embeddings after changes. Only maintainers publish trusted procedure versions.

### Retrieval

```mermaid
sequenceDiagram
  participant G as Graph
  participant M as Memory service
  participant D as Scoped store
  G->>M: Authorized task, as-of time and token budget
  M->>D: Read active facts and pinned procedure
  D-->>M: Typed records and provenance
  opt Prior event needed
    M->>D: Filter episodes by owner, time and task
    D-->>M: Candidates with optional similarity scores
  end
  M->>M: Rank, deduplicate and trim
  M-->>G: Evidence IDs and bounded untrusted context
```

Use namespaces (tenant, user, kind) and a separate reviewed procedure namespace. Prefer current explicit input, then task overrides, then valid facts. Rank eligible episodes by relevance then recency with ID tie breaks. Reserve instructions, current task and output capacity first. Drop low-ranked episodes before facts. Ask when evidence conflicts or a required field cannot fit. Revalidate indexed hits against authoritative rows.

## Cross-session recovery

```mermaid
sequenceDiagram
  participant C as New call
  participant A as Gateway
  participant D as PostgreSQL
  participant G as Graph
  participant P as Mock provider
  C->>A: Authenticate and request pending trip
  A->>D: Resolve owned workflow and thread
  alt Missing or ambiguous
    A-->>C: Deny or request selection among owned tasks
  else Authorized selection
    A->>D: Claim workflow revision and bind new session
    A->>G: Inspect checkpoint on original thread
    G->>D: Check pending action and receipt
    alt Unknown provider outcome
      G->>P: Query by original idempotency key
      P-->>G: Receipt or unresolved status
      G->>D: Record outcome or hold for review
    else Waiting for approval
      G-->>C: Present current terms via gateway
      C->>A: Explicit decision for action revision
      A->>G: Resume pending interrupt with verified decision
    end
    G-->>A: Current task status
    A-->>C: Report confirmed state
  end
```

A user is an authenticated principal. A session is one call. A thread identifies a checkpoint history. A workflow identifies one business execution. Default to a dedicated thread per workflow, with independent IDs. New tasks get fresh threads. Resume ordinary turns with new input and use Command(resume=...) only for pending interrupts.

## Proposed relational model

| Entities | Keys and relationships |
| --- | --- |
| users, sessions | Tenant and user form the owner key. Many sessions per owner, each with a unique call ID and timestamps. |
| workflows, session_workflows | Workflow ID, owner, status, revision, lease epoch, unique thread ID and procedure version. Join sessions to workflows many-to-many with matching owner foreign keys. |
| checkpoints | Saver-managed history by thread and checkpoint ID. Resolve ownership through workflow before access. |
| events, episodes | Immutable event ID, owner, session, workflow, event time and redacted evidence. Episode links source events and outcome. |
| facts, sources | Owner, key, value, version, validity interval and scope. One active version per owner and key. Source links connect facts and summaries to events. |
| procedures, embeddings | Procedure ID and version identify reviewed content. Optional vectors reference owner, source version and embedding model. |
| approvals, actions | Workflow has many intents. Approval binds actor, intent digest, revision, expiry and decision. Unique action key per workflow and logical intent stores status and provider receipt. |

## Failure and trust boundaries

- Enforce owner filters before search and database row policies as defense in depth. Never accept caller-supplied identity as authority. Separate recalled data from instructions. Allowlist tools and validate arguments independently.
- Claim work with compare-and-swap revisions and fenced leases. In one transaction verify unexpired approval including price and currency, consume it and reserve the action key. Commit before dispatch. Reuse the key on recovery. If the provider cannot establish outcome, hold for review. No blind retries. Checkpoints cannot atomically commit provider effects.
- On memory timeout ask for missing facts. On checkpoint or ledger outage block mutations. Bound attempts and elapsed time. Treat Redis loss as a cache miss. PostgreSQL simplifies consistency but adds network latency. Defer vector indexing until recall gains justify write and privacy costs.
- Encrypt transport and storage, restrict operational access and redact traces. Default to no raw audio retention. Require consent for persistent personalization. On deletion immediately deny reads, invalidate affected checkpoints and caches, purge source and derived data and track backup expiry. Define retention periods before real data use.

## Phase 5 decision

Use [isolated evaluation snapshots](BASELINES.md) with the production policy and a common typed evidence reader. Reject separate agents with independently tuned prompts because that would change several variables at once. RAM replay makes owner isolation cheap but excludes production network and database overhead. Preserve an independent PostgreSQL crash experiment, with evaluation-only substitutions confined to test processes. Use one guided citation instead of an unvalidated LLM judge. This makes unsupported selections observable while limiting the task to one fact. No runtime route exposes the benchmark or test dispatch adapter. The console imports recorded synthetic data at build time.
