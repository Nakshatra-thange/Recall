# Interview guide

**How does a turn progress?** [Agent](../src/recall/agent/graph.py) initializes a typed turn, streams StateGraph updates from interpretation through validation and planning, validates one ToolNode call and reviews its result. Conditional routes ask for missing slots or return a bounded response. A correction invalidates earlier options.

**What happens during a superstep?** Independent nodes run from the same preceding state. [Memory flow](../src/recall/memory/flow.py) joins semantic and episodic branches before assembly. The rows reducer concatenates updates. [Conversation history](../src/recall/agent/state.py) retains twenty messages. Parallel writes require a defined merge rule.

**Why distinguish a Store from a checkpointer?** A thread snapshot captures graph progress. [Repositories](../src/recall/memory/repository.py) separately authorize user-scoped facts and episodes across threads. The memory graph uses a Store for trusted procedures. Deleting one preference does not purge a checkpoint.

**What belongs in Runtime context?** The per-turn Session carries identity, time and access to scoped resources outside model-controlled text. Server identity determines the namespace.

**When does structured lookup beat vectors?** Exact keys retrieve explicit defaults without embedding the query. Similarity can find related past searches, including wrong destinations. [Policy](../src/recall/memory/policy.py) combines lexical, vector and freshness signals. A verified past search is episodic evidence and never a current fare.

**How do corrections and conflicts work?** Compare effective times, reject older updates and retain versions. Temporary requests should override this task only. Deletion removes stored content. Ties depend on arrival order. The late-budget case isolates that choice.

**What does interrupt persist?** [Durable graph](../src/recall/durable/graph.py) pauses for a specific proposal. [Service](../src/recall/durable/service.py) authorizes its owner and resumes via Command. Replay can re-enter a node. Keep irreversible operations outside the pre-interrupt path.

**Why add an action ledger?** [Storage](../src/recall/durable/storage.py) uses a stable workflow, approval and fingerprint digest. A receipt can survive process death before checkpointing. Reconciliation checks the receipt and holds unknown outcomes. Idempotency depends on provider behavior.

**What does barge-in cancel?** [Bridge](../src/recall/voice/bridge.py) invalidates stale output. Stopping playback cannot roll back a committed simulated reservation. Test client playout separately from server events.

**How was context engineered?** [Strategies](../eval/strategies.py) bound evidence after ranking and keep procedure and task outside that budget. A shorter prompt may drop evidence. The model may also ignore evidence that survived.

**How would you defend the evaluation?** Inspect [trial checks](../eval/study.py) and [paired analysis](../eval/report.py). Distinguish source retention, citation, actual state and tool arguments. Resample personas, report ties and expose failures. The abstention failure makes this a poor proxy for unrestricted conversational ability.
