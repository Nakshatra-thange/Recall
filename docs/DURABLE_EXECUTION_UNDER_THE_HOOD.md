# Following an interrupted reservation

## Storage lifecycle

1. [Service.setup](../src/recall/durable/service.py) serializes setup, applies migration 002 and awaits Saver.setup. Saver extends the official AsyncPostgresSaver with timings. See the [PostgreSQL configuration examples](https://docs.langchain.com/oss/python/langgraph/add-memory).
2. Service.call inserts a registry row with owner, workflow, thread and initial text. config supplies the stored configurable.thread_id. The caller never supplies a graph thread for mutation. build compiles a fresh graph over the same saver database.
3. With synchronous durability, LangGraph persists superstep boundaries before the next step runs. The saver reconstructs channel values from checkpoint metadata, versioned blobs and task writes. Pending writes can retain task output before a full step commits. They do not constitute a provider receipt. aget_state exposes values, next nodes, interrupts, checkpoint configuration and parent configuration. aget_state_history lists snapshots. See [persistence](https://docs.langchain.com/oss/python/langgraph/persistence).
4. A selected result enters quote. The resulting proposal is persisted before approval calls interrupt. That node does not generate IDs or contact the provider before pausing. The process can terminate at this point.
5. On a later invocation /resume resolves the owner's unique open workflow or asks for an ID. A pending review returns the stored proposal. Only a validated decision passes Command(resume=...) into the same thread. The interrupted function runs again from the beginning. The matching interrupt returns the decision. See [interrupt semantics](https://docs.langchain.com/oss/python/langgraph/interrupts).
6. An accepted decision reaches execute. The graph revalidates terms and [Run.dispatch](../src/recall/durable/storage.py) claims the ledger entry. Run.settle looks up the simulated provider receipt and verifies the fingerprint. If provider commit preceded a crash, the next execute reconciles without inserting a second receipt.

```mermaid
sequenceDiagram
 participant A as Session A
 participant R as Registry
 participant G as Durable graph
 participant S as PostgreSQL saver
 participant B as Session B
 participant L as Ledger
 participant P as Simulated provider
 A->>R: Create owned workflow
 A->>G: Search and select
 G->>S: Save proposal and interrupt
 G-->>A: Exact terms and approval ID
 Note over A,S: Process exits
 B->>R: Resolve authorized thread
 B->>S: Read checkpoint and interrupt
 B->>G: Approve current proposal
 G->>S: Persist accepted decision
 G->>L: Claim stable key
 G->>P: Simulate reservation
 P-->>G: Persistent receipt
 G->>L: Verify and store reference
 G->>S: Save completed state
 G->>R: Project latest head
```

## Different meanings of restart

- Resume continues the current task. An interrupted decision needs a Command. An unfinished non-interrupted superstep uses an invocation with None. A completed boundary can be projected without executing a node.
- Retry attempts a known failed operation again under a bound. The [retry policy](https://docs.langchain.com/oss/python/langgraph/fault-tolerance) applies only to quote timeouts. A missing provider response first requires reconciliation.
- Historical replay can rerun subsequent nodes, including effects. RECALL deliberately does not expose this for reservation graphs.
- /fork reads a historical snapshot and supplies only trip fields to a new in-memory, read-only search graph. This application-level fork cannot call dispatch or write long-term memories. It does not mutate the original checkpoint. See [time travel](https://docs.langchain.com/oss/python/langgraph/use-time-travel).

Inspect [the restart trace](trace-success.jsonl) for the same thread across different session IDs. In [the post-provider crash trace](trace-after_provider.jsonl), the first execute starts without an end event. Another process starts execute and records recovery with the same action ID and attempt count. The local checkpoint and external receipt commit independently. The latter closes the uncertainty window only because this mock exposes stable provider lookup.
