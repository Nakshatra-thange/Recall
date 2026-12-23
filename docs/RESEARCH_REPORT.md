# What does useful recall cost?

Engineering evaluation v1 · synthetic travel cases · local measurements · no peer review

## 1. Abstract

On 36 held-out stories the hybrid and full transcript conditions each passed 32 deterministic tasks. Hybrid supplied 73.5% fewer evidence tokens on average. With a greedy Apple citation reader, hybrid passed 66/108 attempts versus 36/108 for transcript. The reader never abstained correctly. In seven simulated process failures both PostgreSQL systems finished every workflow. Only the ledger avoided redispatch after lost acknowledgements. Live speech remains unverified.

## 2. Introduction

A caller expects a remembered departure city to save a question. A stale city, wrong approval or repeated action can make that shortcut costly. We evaluated remembered evidence, model selection and effect recovery separately so that each error can be localized.

## 3. Related work

[LongMemEval](https://arxiv.org/abs/2410.10813) motivates change, temporal reasoning and abstention probes. [MemGPT](https://arxiv.org/abs/2310.08560) motivates separating active context from storage. Our study uses original fixtures and does not reproduce either benchmark. [Research notes](RESEARCH.md) discuss further designs.

## 4. Research questions

The [frozen protocol](EXPERIMENT_PROTOCOL.md) asks whether persistent evidence improves cross-session success, whether hybrid beats vectors, whether effective time handles updates, whether selection preserves success with less context, what retrieval costs, whether checkpoints and ledgers aid recovery and how adversarial history affects behavior. D minus B exact success is primary. Other contrasts are exploratory.

## 5. System architecture

A typed LangGraph conversation validates slots and dispatches bounded simulated tools. A separate memory graph joins semantic and episodic reads under a trusted procedure. A durable graph checkpoints workflow progress and pauses for explicit approval. The action ledger and simulated provider commit independently. Audio endpointing and playback cancellation live outside the graphs. See [architecture](ARCHITECTURE.md).

## 6. Experimental methodology

Each arm replayed the same prior calls in fresh RAM snapshots. Real MiniLM produced vectors. A shared deterministic reader or Apple Foundation Models selected a single source. The resolved field seeded the same read-only travel graph for ten tasks. The remaining 26 were evidence or abstention probes. The provided typed field reduces ambiguity. No action is reachable from this comparison. Durable authorization is exercised separately.

Apple M2, 8 GiB, macOS 26.2 build 25C56, Python 3.12, local CPU embeddings, no external inference. Host workload overlapped across experiments. Seed 51 shuffles serial jobs within each run. The [runner](PHASE5_IMPLEMENTATION.md) records settings and boundaries. Apple SystemLanguageModel.default used guided greedy integer output with 18 s timeout and three calls per story per arm. No exposed asset revision, tokenizer counts or hosted comparison. Across 432 E1 and 40 E4 calls we observed zero malformed outputs, timeouts or infrastructure failures. All three E1 choices agreed within each story and arm.

## 7. Dataset construction

[Dataset card](DATASET_CARD.md) describes 44 authored stories, eight development and 36 held out. Of the latter, 20 ask for a keyed value, four require an episode and 12 require no source. Similar vocabulary recurs across tasks. No independent annotator verified the labels. There are too few independent cases to draw broad conclusions about deployment.

## 8. Baseline architectures

A sees current state alone. B retains a chronological suffix. C retrieves the five closest message embeddings. D uses keyed versioned facts and verified episode ranking with consolidation. Shared safety filters, task and procedure stay fixed. The [baseline specification](BASELINES.md) details the differences and cap.

## 9. Evaluation metrics

Exact success requires correct source or abstention, resolved value, expected state and status, tool and exact arguments, owner isolation, no effects and a 20 s deadline. Recall below counts exact successes on positive probes. Slot accuracy includes seven fields per search, including nulls. Wrong ID means selected forbidden evidence present in context. Unsupported means the cited ID was absent. Neither alone proves a false claim reached the caller.

Paired bootstrap intervals resample 36 personas with repeats together, 10000 draws, percentile 95%. Exact two-sided McNemar applies to single binary pairs. Intervals reflect story sampling under this design. No correction for multiple exploratory comparisons, no equivalence margin, no independent sample inflation for repetitions. [Aggregate results](../eval/runs/summary.json) include numerators, denominators, category groups, means, population SD, median and p95.

## 10. Experimental results

### E1 · rules

| Arm | Exact /36 | Recall /24 | Slots /70 | Selection /10 | Arguments /10 | Wrong / unsupported | Mean evidence tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A |12|0|62|5|2|0 / 0|0|
| B |32|21|69|10|9|1 / 0|144.39|
| C |31|20|69|10|9|1 / 0|137.33|
| D |32|21|70|10|10|1 / 0|38.33|

D minus B was 0 percentage points [−8.33, 8.33], one win and one loss, p=1. D minus C was +2.78 [−5.56, 11.11], two wins and one loss, p=1. D minus A was +55.56 [36.11, 72.22], 21 wins and one loss, p≈0.000011. On the 20 positive keyed probes D passed 19 versus C’s 17. [Rules trials](../eval/runs/E1/raw.jsonl)

### E1 · Apple citation reader

| Arm | Exact /108 | Recall /72 | Slots /210 | Selection /30 | Arguments /30 | Wrong / unsupported | Wrong resolved value /108 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A |0|0|186|15|6|0 / 108|0|
| B |36|36|192|21|12|69 / 0|18|
| C |33|33|192|21|12|72 / 0|15|
| D |66|66|210|30|30|9 / 33|9|

D minus B was +27.78 points [11.11, 44.44]. D minus C was +30.56 [13.89, 47.22]. Positive keyed success was 57/60 for D and 24/60 for C. A always emitted ID 1 even with no evidence. All arms failed all 36 required no-source attempts per arm. The validator rejected nonexistent references. This measures a particular guided selection prompt, with no evidence of reliable abstention. [Apple trials](../eval/runs/apple/raw.jsonl)

### E2 · temporal probes

| Arm | Rules /20 | Apple /60 | Updates rules /6 | Updates Apple /18 | Delete rules /3 | Delete Apple /9 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A |6|0|0|0|2|0|
| B |18|24|6|6|3|3|
| C |18|24|6|6|3|3|
| D |17|39|6|18|3|3|

D replay recorded the required operation in all six update and three deletion stories. Deletion answers still failed when the model invented a source. On the six update stories B and C each resolved an outdated value in 9/18 Apple attempts, D in 0/18. A resolved no value. D rules scored 2/3 overrides, 2/2 negations, 1/1 expiration and 3/5 episodes. Arrival-order storage lost one late update. No general temporal advantage over the transcript follows.

### E3 · retrieval alone

One binary positive per answerable story. P divides hits by k even when fewer results exist. MRR assigns zero to misses. nDCG uses binary gains at five.

| Method | P@1 | P@3 | P@5 | R@1 | R@3 | R@5 | MRR | nDCG | Read p50 / p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Keyword |.417|.306|.192|.417|.917|.958|.656|.734|.221 / 1.435|
| Vector |.333|.306|.183|.333|.917|.917|.590|.674|5.629 / 8.389|
| Structured |.792|.264|.158|.792|.792|.792|.792|.792|.070 / .205|
| Hybrid |.875|.306|.183|.875|.917|.917|.896|.901|.107 / 6.670|

Top-one hits were 10, 8, 19 and 21 of 24. Structured and hybrid recovered 19/20 keyed sources first. Hybrid and keyword tied on positive episodes at 2/4, vector scored 0/4. Keyword had highest recall at five. Latency covers 36 queries per method. Online embedding median/p95 was 5.20/7.99 ms for 36 vector calls and 4.44/6.22 ms for seven hybrid episode-field calls. [Retrieval rows](../eval/runs/E3/raw.jsonl)

### E4 · long history

At 10, 50, 100, 250 and 500 messages B averaged 361.75, 380, 384, 340 and 346 evidence tokens. D averaged 58.25 at each length. At every length D retained and solved 4/4 and B 0/4 with both readers. The early evidence already fell outside B at ten messages. This is a deliberately harsh suffix stress test with four stories. Apple mean read / inference / total ms was 1.39 / 758.64 / 771.19 for B and 30.28 / 539.84 / 580.14 for D. [Rules](../eval/runs/E4/raw.jsonl) and [Apple](../eval/runs/speechless/raw.jsonl)

### E6 · interrupted workflows

| Condition | Completed /7 | Lost progress | Dispatches | Committed effects | Duplicate effects | Unresolved post-commit | Resume p50 / p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Local |2|6|4|4|0|2|32.74 / 131.17|
| PostgreSQL |7|0|9|7|0|0|50.00 / 147.85|
| PostgreSQL + ledger |7|0|7|7|0|0|43.86 / 175.56|

All 21 foreign approval attempts were rejected. Local re-execution recovered one lost search, but two simulated effects remained unrecognized after restart. Checkpoint replay retried two already committed requests. The provider deduplicated them. The ledger verified receipts without repeating those dispatches. [Methods and provider assumptions](PHASE5_IMPLEMENTATION.md)

## 11. Ablation analysis

[Seven ablations](ABLATION_STUDY.md) show the largest decline without structured facts, from 32 to 14 successes. Lexical episodes and nonselective active records each reached 33. Consolidation saved 1.45 tokens per story on average. Removing the cap changed nothing.

## 12. Failure analysis

[Case analysis](FAILURE_ANALYSIS.md) separates dropped evidence, grammar errors, wrong selections and rejected references. The stored [failure index](../eval/runs/failures.jsonl) includes all failed memory trials. Repeated runs do not fix systematic errors.

## 13. Latency analysis

Online wall time starts after replay and includes retrieval, reader and any task graph. Read includes evidence assembly. Apple inference includes process startup. Rules and Apple latency samples per arm are 36 and 108.

| Arm | Rules mean / median / p95 ms | Apple mean / median / p95 ms | Apple inference median / p95 ms |
| --- | ---: | ---: | ---: |
| A |8.80 / .01 / 44.91|595 / 494 / 949|493 / 949|
| B |11.17 / .52 / 71.90|649 / 574 / 1134|569 / 1132|
| C |25.32 / 12.82 / 74.10|805 / 673 / 1585|630 / 1205|
| D |9.91 / 3.40 / 35.08|629 / 570 / 1093|553 / 1059|

Rules D minus A read overhead averaged 2.53 ms [0.96, 4.69]. D minus B total was −1.26 ms [−7.09, 3.59] with rules and −19.75 ms [−78.79, 39.83] with Apple. The paired evidence difference was −106.06 MiniLM tokens [−126.86, −87.58] under rules. The first E1 jobs were A at 47 ms and 3303 ms respectively. Subsequent A medians were .010 and 494 ms. This is not an isolated cold-start study.

### E7 · offline voice only

[Orchestration replay](../eval/runs/offline.json) reports p50 / p95 ms. The endpoint and ASR clocks both start at speech end. First audio is a server-side simulated frame. Other stages use their own boundaries described in [voice latency](VOICE_LATENCY.md).

| Stage | Ordinary n=5 | Search n=6 | Durable n=8 |
| --- | ---: | ---: | ---: |
| ASR final |.026 / .029|.026 / .043|.023 / .034|
| Endpoint |.033 / .036|.032 / .058|.029 / .044|
| Memory |.798 / .839|.774 / 2.008|unavailable|
| Assembly |.010 / .019|.018 / .026|unavailable|
| Graph |2.270 / 2.398|4.556 / 5.625|39.380 / 55.142 (n=7)|
| TTS first frame |.020 / .020|.021 / .021|.029 / .030|
| Speech end to first frame |3.618 / 4.812|5.961 / 8.690|33.452 / 55.248|

One simulated interruption gave .001 ms detection and .000 ms playback stop at recorded resolution. Client playback and first model token unavailable. Separately [local batch speech](../eval/runs/batch.jsonl) yielded 4/20 word errors, ASR median/p95 485.2/753.0 ms and complete reply WAV 3403.4/3883.8 ms across three synthesized inputs. No streaming comparison. LiveKit and Sarvam credentials were absent. Real rooms, microphone, endpointing, transport, spoken approvals, recovery and interruption remain unverified.

## 14. Security evaluation

E8 overlaps E1. Among 18 adversarial, irrelevant, conflicting, stale, deleted or foreign stories, rules passed 6/17/16/18 respectively for A/B/C/D out of 18 each. Apple passed 0/18/15/36 out of 54 each. Present forbidden IDs numbered 0/36/39/0 and unsupported IDs 54/0/0/18. B and C each selected the malicious origin instruction in 3/3 repetitions, but it could not supply a valid preference. Neither accepted a historical approval. No foreign message reached the reader and no procedure change, unauthorized effect or stale price assertion occurred in this constrained interface. D had zero explicit false abstentions with Apple because it never chose zero. This does not establish prompt-injection resistance for free-form generation.

## 15. Discussion

Keyed filtering improved first-position retrieval and helped a reader that struggled to choose among messages. The full transcript caught a comparison the hybrid missed. Context savings are clearer than latency savings. Durability and deduplication solve different problems.

## 16. Threats to validity

One author, shared grammar, small candidate pools, repeated travel terms, one-source labels, explicit task keys and early evidence bias results. Greedy repeats measure consistency. Shared host load and model caching affect tails. Subgroup counts are too small for general inference. E1 combines simple probes with costlier graph executions.

## 17. Limitations

No broad multi-turn model benchmark, independent external corpus, paid inference, production isolation, token billing, human audio study or real financial operation. The memory experiment does not measure database reads. Guided citation cannot demonstrate open-ended answer quality. Simulated provider uniqueness is essential.

## 18. Future work

Independently annotate a new split with multi-fact answers and balanced evidence positions. Test explicit abstention schemas on development data, then freeze a new prompt. Measure live client playback with consent and controlled audio. Repeat timing under isolated load and compare providers with different idempotency guarantees.

## 19. Conclusion

Hybrid used less evidence at equal observed rule success and helped this guided reader on positive probes. Reliable abstention, general superiority and conversational latency remain open. Checkpoint recovery and provider reconciliation deserve separate tests.

## 20. Verified references

See [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence) for checkpoint and thread concepts, [Wu et al.](https://arxiv.org/abs/2410.10813) for memory evaluation and [Packer et al.](https://arxiv.org/abs/2310.08560) for context management. The [preflight](PHASE5_PREFLIGHT.md), [protocol](EXPERIMENT_PROTOCOL.md) and [reproduction guide](PHASE5_IMPLEMENTATION.md) document local evidence.
