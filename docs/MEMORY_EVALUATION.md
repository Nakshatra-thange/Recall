# Memory evaluation, version 1

Run from the project root after activating the locked environment and exporting PYTHONPATH=src.

```sh
python -m recall.evaluate_memory dev
python -m recall.evaluate_memory heldout
python eval/consolidation.py
```

The [development](../eval/dev-v1.jsonl) and [held-out](../eval/heldout-v1.jsonl) fixtures use separate synthetic identities and different cities and preferences. They share templates. Each prior utterance starts a new thread. p0 and p1 resolve to actual generated IDs from those threads. Other seed IDs identify expired or foreign records. Active expectations describe semantic slots, task expectations describe tested fields and retrieval includes pre-write evidence. The injected clock is the Phase 1 fixture. No paid services are used.

## Observed RAM results

[Recorded output](../eval/results.jsonl) from one run per split. Counts are numerators and denominators.

| Metric | Development | Held out |
| --- | ---: | ---: |
| Expected outcome and operation | 11/11 each | 11/11 each |
| Extraction precision and recall | 8/8 each | 8/8 each |
| Update and deletion | 1/1 each | 1/1 each |
| Retrieval precision and recall | 5/5 each | 5/5 each |
| Cross-session recall | 2/2 | 2/2 |
| Temporal checks | 2/2 | 2/2 |
| Unauthorized retrieval | 0/11 | 0/11 |
| Forbidden evidence | 0/11 | 0/11 |
| Incorrect personalization | 0/5 | 0/5 |
| Mean estimated context units, 11 turns | 364.455 | 361 |
| Mean retrieval path, 11 turns | 1.603 ms | 1.524 ms |
| Mean write, 8 operations | 0.071 ms | 0.059 ms |
| Mean total turn, 11 turns | 6.227 ms | 5.710 ms |

Extraction uses a non-NOOP operation with matching operation and resulting semantic state. Episode ADD correctness here checks the operation, with content tested separately. Retrieval counts micro ID matches in assembled evidence with episode k=3 and independent structured keys. An update or deletion reads its target before the change. Unauthorized rate counts foreign seed exposure across turns, with only one explicit foreign seed per split. Incorrect personalization counts labeled task mismatches. Temporal probes cover expiry and deleted history. Read timing includes memory graph scheduling and assembly minus synchronous write timing. Context units are serialized bytes as a conservative token proxy. These are local timings, not service targets.

A separate repeated-search probe measured 3 evidence IDs, 868 estimated units and 3.293 ms retrieval before consolidation versus 1 ID, 510 units and 2.554 ms afterward. Only identical summaries were removed. A single paired observation cannot establish a latency effect.

## Database verification

With the isolated service enabled, pytest exercised PostgreSQL 17.12 and pgvector 0.8.7. A new interpreter recovered an existing preference. A forced duplicate primary key rolled back supersession. Concurrent writes retained the latest effective value. Another user received no records. A matching vector exceeded 0.99 cosine similarity and deletion removed the active preference. These are correctness checks. The table above does not measure PostgreSQL latency.

Small overlapping templates and synthetic hash vectors cannot measure semantic generalization, model accuracy, tenant security or production reliability. No model comparison or significance claim is made. Phase 5 remains separate.
