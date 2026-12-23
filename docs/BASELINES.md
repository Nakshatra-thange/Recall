# Information available to each reader

The [snapshot interface](../eval/strategies.py) builds independent stores from the same past events, then retrieves by request and typed field. The model receives the request, field, procedure and surviving messages with IDs, role, call and relative day. Current state is empty. Procedures come from the reviewed table. All arms exclude foreign and expired records. Explicit forgetting removes earlier parseable values for that key even in transcript baselines. This tests a shared deletion policy on controlled data, without promising general redaction.

| Arm | Evidence |
| --- | --- |
| A | Empty history. Current request remains visible. |
| B | All authorized messages in arrival order, dropping oldest whole messages until the suffix fits. |
| C | One unit per message. Exhaustive normalized MiniLM cosine, stable ties by arrival, best five. No semantic preference filter. |
| D | Production candidate extraction, RAM transition rules and duplicate consolidation. Read active facts by exact key. For an episode request apply production city and provenance filters and score up to five using 0.5 cosine, 0.3 lexical overlap and 0.2 recency. Map records back to original messages. |

E3 keyword uses query word overlap with stable arrival ties, retaining even zero-score tail items up to five. Structured returns active keyed facts only. MiniLM uses attention-mask mean pooling, unit normalization and revision 1110a243fdf4706b3f48f1d95db1a4f5529b4d41. History vectors are cached by immutable text. Candidate sets never cross trials. Query inference is timed afresh where used. Model load and warm-up precede measurement. Evidence cap is 384 MiniLM tokens summed per JSON message without special tokens. It excludes shared instructions, task fields and list framing. This is not Apple billing or total prompt length.

[Study](../eval/study.py) uses a deterministic grammar reader or one Apple call. Both return one evidence ID, zero for none. The common resolver checks membership, type and source content. Search runs use the resulting seed in a fresh Agent. Explicit slots win. Other probes return the resolved value or abstain. No arm can dispatch a write. E6 independently exercises the durable graph. This benchmark isolates retrieval and citation with a supplied field, bypassing conversational intent discovery, the normal context serializer and full multi-slot planning. Same governance can aid baselines. Short histories limit vector discrimination. Rule selection shares grammar with indexing. Treat these as conditions on the implementation.
