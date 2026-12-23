# PostgreSQL memory schema

The idempotent [001 migration](../migrations/001.sql) runs at Postgres startup from the source checkout. Compose separates the development volume on 55432 from the temporary recall_test service on 55433. Both bind to loopback. The psycopg pool uses one to four connections, a four-second acquisition timeout and three-second SQL statement deadline.

## One row per version

The memories table uses a UUID primary key and a unique (owner, kind, slot, version) tuple. Kind is semantic or episodic. A semantic slot names the preference. An episode slot identifies a source request. An additional source uniqueness constraint prevents replay within a slot. A partial unique index permits only one active version per logical key. Effective and optional expiry are timestamptz. The JSONB payload is the serialized Record with content, created/updated timestamps, provenance, thread, source request/message ID, metadata and version. Indexed fields are projected from that same record in one transaction. IDs refer to synthetic users and local threads. There are no persistent workflow tables or cross-process transcript foreign keys.

## Access patterns

- Structured reads constrain owner, kind, active status, effective time, expiry and optional slot array. Metadata containment supports fields such as action and destination. A recent index supports chronological access. This is current-state retrieval, not a historical reconstruction API.
- A GIN expression index supports full-text filtering. The current query uses full-text match in ordering and exact cosine distance on a nullable vector(384). It considers at most 200 returned candidates before Python reranking. Sorting can scan the eligible scope. No approximate index is claimed or needed for these fixtures. The [pgvector reference](https://github.com/pgvector/pgvector) describes cosine distance and approximate index options.
- Writing takes a transaction-scoped advisory lock on the owner/category/key tuple, then locks existing versions. This covers concurrent first inserts as well as updates. Reject older events and repeated sources. Equal event times follow transaction order. A conflict supersedes the active version before inserting the next. An insert failure rolls back that transition. Loading an entire key history is a scale limitation.
- Forgetting marks all versions of the preference deleted, scrubs content and metadata, nulls embeddings and adds a tombstone. Prior versions cannot become active by expiring a newer version. Explicit later evidence can establish a new value. Duplicate episode consolidation uses the same removal mechanism while retaining source identifiers.

Logical deletion removes active access. Physical purge would remove rows and address retained backups, logs and other copies. There is no automatic purge or agreed retention period. Deleted source IDs remain for replay protection. Forgetting a preference does not erase independent trip records or previous local chat messages. Development reset clears a thread, independently of persistent memory.
