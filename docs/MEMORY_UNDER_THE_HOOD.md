# Follow a memory through the agent

Paths are relative to src/recall. Start with agent/graph.py, then follow memory/flow.py, memory/policy.py and memory/repository.py.

## Save, update and forget

```mermaid
sequenceDiagram
 participant U as CLI
 participant A as Agent.turn
 participant M as Memory.prepare
 participant S as Session.save
 participant R as Repository
 U->>A: I prefer Air India
 A->>M: Trusted user, thread, request ID and clock
 M->>R: Read active airline slot
 R-->>M: No active preference
 M->>S: Message and relevant evidence
 S->>S: extract and record
 S->>R: write ADD
 R-->>S: Committed operation
 M-->>A: Reply through runtime context
 A-->>U: Preference saved
```

1. Agent.turn creates a request ID and supplies the authenticated-by-assumption development identity separately from message text. semantic uses extract to identify the relevant key without scanning history.
2. Memory.finish retrieves the reviewed procedure and assembles evidence. Session.save invokes extract against existing records. Matching a known airline produces a typed Candidate. record attaches the owner from Session.
3. Postgres.write runs transition while holding a lock. A duplicate does not need a new version. A successful preference edit returns through Agent.interpret without a travel call.
4. In a fresh thread, “I now prefer IndiGo” changes the active value. “I don't have an airline preference anymore” scrubs versions and adds a deletion marker. A general flight request cannot revive a superseded value.

## Recall in another conversation

```mermaid
sequenceDiagram
 participant C as New thread
 participant G as Memory.prepare
 participant R as Repository
 participant P as Procedure store
 participant A as Travel graph
 C->>G: Find something similar to my previous Bangalore trip
 par Exact preferences
 G->>R: semantic by owner and keys
 R-->>G: Valid facts
 and Historical search
 G->>R: episodic with query vector
 R-->>G: Scoped candidates
 end
 G->>P: runtime.store.aget
 P-->>G: Versioned procedure
 G->>G: Merge rows and assemble bounded context
 G->>A: Session via runtime context
 A-->>C: Verified historical summary only
```

Memory.episodic calls policy.rank. Historical text never becomes a tool plan. For a new search, providers/mock.py Mock.personalize uses validated defaults after merging the current patch. “Tomorrow I need a morning flight” overrides an evening preference for this task. Only an explicit stable update changes the preference. A verified successful tool result becomes a summary via Session.save after the travel graph finishes.

Use /context for attributed context and /retrieve Bangalore for scores. /trace shows application nodes in the travel graph. Debug output adds a memory timing and operation record. /new changes the thread without changing the user. /reset deletes local checkpoints only.
