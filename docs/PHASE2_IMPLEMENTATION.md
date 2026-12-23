# Phase 2 implementation

The CLI enables memory. A bare Agent retains the Phase 1 behavior so the original 34 tests and the historical baseline can run unchanged. Inject Memory(RAM()) or Memory(Postgres()) for the extended workflow.

## Where data lives

| Information | Authority | Lifetime |
| --- | --- | --- |
| Travel state and active messages | InMemorySaver under a user and thread pair | Local process or reset |
| Semantic versions and verified episode summaries | One Repository selected at startup | PostgreSQL dev volume or process-local RAM |
| Procedures | Reviewed PROCEDURES constant in flow.py, served by LangGraph InMemoryStore | Version 1 rebuilt at startup |
| Retrieval context and timings | Session in Memory.last | Last turn per user and thread in process |

[LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence) separates thread state from stores. We reviewed [PostgresStore and runtime access](https://docs.langchain.com/oss/python/langgraph/add-memory). The procedure node uses the BaseStore API via runtime.store.aget. Relational user data needs atomic version changes, tombstones and temporal predicates. Using a parallel PostgresStore copy would require synchronization. The repository instead maps the logical namespaces (user, semantic) and (user, episodic) to owner and kind predicates. The separate (trusted, procedures) namespace is inaccessible through the user repository.

## Execution

Memory.prepare passes a trusted Session through context_schema. The uncheckpointed retrieval graph fans out to semantic and episodic in the same superstep. Both return lists of records. Annotated with operator.add, rows merges their writes at the barrier. The join waits for both and prioritizes structured records. Procedures are selected at assembly. Acknowledgements bypass the graph. A procedural lookup after failure or clarification marks the final stage. Backend route validation, allowed call matching, simulation-only tools and bounded retries remain in the travel graph.

The original seven-node graph receives Session as runtime context. It still has a 12-node ceiling and two tool attempts. Retrieval adds two application supersteps with no loops. Agent.turn calls Session.save for a successful tool result separately after graph completion. It awaits that write for deterministic inspection. Consolidation is explicitly invoked out of band. No clients enter checkpoints.

## Policies

- Exact key lookup for preference edits. Other travel requests can fetch six allowed keys. Selection can skip semantic reads. Episode search runs on previous, similar or last-trip phrasing. Never replay historical quotes. The mock model consumes origin, mode, departure and budget defaults only. Airline and seat remain inspectable preferences because no provider supports those filters.
- The extractor accepts narrow affirmative preference statements and explicit deletion. Existing values and source references distinguish ADD, UPDATE, DELETE and NOOP. Ordinary requests do not create permanent preferences. Search, inspection and explicit option selection create compact verified summaries. No confirmed status exists in this tool set.
- Context prioritizes trusted instructions, procedure, current task and message, attributed evidence by ID and up to four recent messages. A UTF-8 byte count of serialized JSON serves as a conservative estimate, default 4096. Oversized required inputs produce a refusal to assemble. Optional items drop whole. Preference text is excluded from recent context. Structured task state makes a separate rolling prose summary unnecessary here. Explicit patches win. Inherited fields are reconsidered at the next search.
- Episodic ranking requires verified provenance and matches named cities. Similarity is clamped to [0,1], keyword coverage divides matching unique query words by all unique query words, recency is 1/(1 + age in days/30). Weights 0.5, 0.3 and 0.2 are heuristics. Default k is 3 for episodes. Exact structured evidence has a separate budget. A missing vector falls back to keywords and recency. Very broad previous-trip probes can return recent items.
- Embeddings use a deterministic hash by default. Local in embedding.py optionally posts batches to an operator-provided loopback /embed service configured for sentence-transformers/all-MiniLM-L6-v2. Inject Local() as encoder. Requires a separately provisioned compatible CPU or GPU inference service, model download, disk and RAM for weights and runtime. No automatic download or real model test. Two-second HTTP timeout, 384 finite dimensions, normalization and model-ID filtering on database search. Use a separate database or re-embed when switching models.
- Consolidation groups exact summaries within a thread and retains the newest. It does not merge across unrelated calls. [Schema](MEMORY_SCHEMA.md) describes conflict ordering and retention.

## Limits and failures

A failed read permits an unpersonalized search with a warning. An explicit write outage cannot claim success. A failed episode write leaves the simulated result intact and emits a warning. CLI startup fails closed when PostgreSQL cannot open. No automatic fallback to a second database. Procedure text and memory cannot register a tool. Free-form episode output must match a restricted summary pattern.

The CLI is a development inspector. Synthetic IDs are trusted inputs with no authentication or row-level security. Local checkpoints, logs and historical episodes are separate from preference deletion. Never use sensitive data. There is no crash-safe handoff between graph and episode write. See [measured results](MEMORY_EVALUATION.md).
