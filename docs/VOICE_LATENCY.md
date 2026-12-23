# Voice latency measurements

[timing.py](../src/recall/timing.py) uses a context-local perf_counter timeline. Turn.event exposes elapsed milliseconds only when both timestamps exist. Do not add overlapping stages.

| Metric | Start → end |
| --- | --- |
| ASR finalization | Speech end → final transcript |
| Endpointing | Speech end → decision |
| Memory | Memory graph start → joined evidence and procedure ready |
| Context | Assembly start → assembled data |
| Graph | Travel graph entry → completion, or durable service boundary |
| LLM first token | Inference start → first nonempty chunk |
| Tool | First execute entry → first attempt return |
| TTS | Synthesis start → first frame |
| First audio | End-of-turn decision → first server frame |
| Barge detection | Fixture onset → detection |
| Stop | Detection → interruption acknowledgement |

Speech onset, first partial, response availability, server speaking state and playout completion are separate timestamps. Physical onset and audible stop require client instrumentation. Guided JSON can arrive as one chunk. Durable graph timing includes service access. The isolated child search does not propagate inner spans.

## Controlled harness

One local run of [voice.py](../eval/voice.py) on Apple Silicon used tone fixtures, synthetic embeddings, RAM personalization and PostgreSQL for reservations. Values are milliseconds, median and nearest-rank 95th percentile. Immediate fake providers measure scheduling and orchestration. The live 1.5-second target remains unverified.

| Stage | Tool-free p50 / p95, n=5 | Search p50 / p95, n=6 |
| --- | ---: | ---: |
| ASR finalization | 0.031 / 0.037 | 0.027 / 0.049 |
| Endpointing | 0.038 / 0.048 | 0.035 / 0.067 |
| Memory | 0.895 / 0.939 | 0.776 / 2.418 |
| Context | 0.010 / 0.022 | 0.017 / 0.028 |
| Graph | 2.327 / 2.526 | 4.641 / 7.267 |
| Tool | unavailable | 0.424 / 1.345 |
| TTS | 0.020 / 0.022 | 0.022 / 0.026 |
| First audio | 3.759 / 5.314 | 6.138 / 11.226 |

Eight durable turns had first-frame p50 48.534 and p95 119.481. Seven entered the durable service with p50 52.765 and p95 119.184. One ambiguous approval was rejected first. One synthetic interruption measured 0.001 ms detection and 0.000 ms stop rounded to three decimals. Neither is an acoustic measurement.

## Optimization experiment

We compared offloading every model operation with keeping only the exact deterministic Mock parser and planner inline. Blocking providers still run in threads.

| First frame | [Baseline](../eval/voice-baseline.json) p50 / p95 | [Inline mock](../eval/voice-results.json) p50 / p95 |
| --- | ---: | ---: |
| Ordinary | 3.625 / 5.442 | 3.759 / 5.314 |
| Search | 6.620 / 11.747 | 6.138 / 11.226 |
| Durable | 44.478 / 66.806 | 48.534 / 119.481 |

Mixed results and tiny samples preclude a speedup claim. The inline path avoids scheduling threads for local work. Existing conditional reads, exact lookup, parallel retrieval and bounded evidence remain. One client per remote model instance enables connection reuse. Redis, live prewarming measurements and background episode commits were deferred. Premature TTS could announce unverified prices. Critical writes remain awaited.

The separate [speech run](../eval/speech-results.jsonl) measured full-file ASR p50 530.0 ms and p95 674.8 ms, and batch input-to-complete-WAV p50 2012.8 ms and p95 3969.8 ms (n=3). These include process and file overhead and cannot estimate streaming first-frame latency.
