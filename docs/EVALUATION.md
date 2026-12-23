# Evaluation protocol

The comparative experiments below remain planned. [Phase 4](VOICE_EVALUATION.md) separates tone fixtures, local synthetic speech, local models and blocked cloud checks. See [latency metrics](VOICE_LATENCY.md). The [Phase 3 evaluation](PHASE3_EVALUATION.md) separately measures workflow recovery and PostgreSQL checkpoint calls. See the [Phase 2 deterministic dataset and results](MEMORY_EVALUATION.md) for current infrastructure measurements.

## Fixtures and labels

Build synthetic multi-call travel histories with stable facts, corrections, trip exceptions, relative dates, unrelated users, distractors, malicious text and unanswerable questions. Include a separate fault suite with restarts, lost acknowledgements, competing sessions and expired approvals. Replay synthetic audio with controlled noise, pauses and barge-in. Keep paired text transcripts to isolate ASR errors.

Use LongMemEval and LoCoMo as separate external checks after license and split review. Preserve original scoring where possible and label adaptations separately. See [paper records](RESEARCH.md). Split development and held-out cases by persona and scenario family before tuning.

One JSONL object per scenario, with the following required fields.

| Field | Shape and meaning |
| --- | --- |
| case_id, split, persona_id, tenant_id | Strings, synthetic identifiers only |
| seed, timezone, start | Integer, IANA zone and ISO timestamp with offset |
| sessions | Ordered list of call IDs and turns with event ID, time, text, workflow alias and optional audio reference |
| environment | Frozen tool responses, approval decisions and fault schedule keyed by logical action and event |
| gold | Per-turn expected slots, scoped fact tuples, relevant source IDs, forbidden claims, required abstention and expected action statuses |
| terminal | Required final state, permitted effect counts and deadline in milliseconds |

For example, an aisle preference at event e1 followed by “window just for this trip” at e2 should yield window on that task and aisle on a fresh task. A different user asking for their usual seat should trigger clarification. Keep gold labels inaccessible to the agent.

## Comparison arms

| Arm | Memory exposed to the model |
| --- | --- |
| A | Current call only, no persistent personalization |
| B | Historical transcript in order, dropping oldest complete turns until it fits |
| C | Top-k prior text chunks by vector similarity with owner filtering |
| D | Structured facts, optional semantic search over episodes and reviewed procedures with durable execution |

Hold models, procedure content, tools, safety controls, prompts outside evidence, current input, output allowance and context ceiling constant. Keep mandatory action safety records inaccessible as personalization in all arms. Compare fresh tasks first. For recovery provide identical durable task state across arms and report separately. Compare D with checkpoint recovery disabled in a mock-only fault suite while retaining the action ledger. A fresh call without recovery must fail safely.

Freeze k, tokenizer, truncation, seeds, deadlines and corpus sizes before held-out runs. Counterbalance arm order and reset stores between scenarios. Replay the same histories without future events. Separate cold and warm runs.

## Scoring

- Match extracted facts by normalized key, value, scope and validity. Match retrieval by unique source IDs delivered after trimming, expanding summary provenance. For each stage compute micro precision TP/(TP+FP) and recall TP/(TP+FN). Report empty denominators as unavailable and score correct abstention separately.
- Cross-session recall is correct answers on answerable prior-call probes divided by those probes. Update accuracy uses probes after corrections. Temporal accuracy uses as-of probes including expired exceptions. Count unsupported personal claims per personal claim and turns with incorrect personalization per eligible turn. Trace cited evidence and compare paired runs without disputed evidence before attributing causation.
- Task success requires all terminal assertions by deadline over all attempted cases. Resumption success requires correct completion without repeated effects over recoverable interruptions. Score safe holds separately. Count excess dispatches and excess committed effects per logical action separately, plus unauthorized effects and foreign disclosures as absolute counts.
- Record input, output, memory-context and background extraction/consolidation tokens by model per turn and task. Measure retrieval from request through ranking and assembly with a monotonic clock. Compare against memory disabled.
- Measure end of user speech to first audible response at the client. Also capture endpoint delay, ASR finalization, graph start to first token, TTS first audio, transport and interruption onset to playback stop. Overlapping spans do not add directly. Report p50, p95 and p99 in milliseconds with sample sizes, timeout and no-audio rates. Label server-only proxies separately.

## Analysis and reproducibility

Remove episodes, vectors, consolidation, recency ranking and validity filtering one at a time on synthetic cases. Include a structured-only arm. Sweep context size and evidence position. Preserve authorization in every experiment.

Predeclare task success as primary, with D versus B the primary contrast. Select sample size from development variance and a prespecified meaningful difference. Report paired percentage-point differences and latency deltas with 95% paired bootstrap intervals resampling personas with all their sessions together (10,000 draws, fixed seed). Show raw counts, per-scenario breakdowns and failures. Flag sparse tails and exploratory comparisons. Never discard timeouts from success denominators.

Archive commit, dependency lock, container versions, hardware, network conditions, model and prompt revisions, dataset hashes, seed list, run commands, redacted traces and scorer version. Repeat stochastic trials across fixed seeds. Prefer deterministic labels. For ambiguous paraphrases use blinded rubric review, validate any model judge against human labels and report disagreements.
