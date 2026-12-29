# Phase 1 · Qwen2.5-0.5B-Instruct on Apple M2

Local engineering observations only. No optimizer, model adaptation, booking service or held-out evaluation was used. See [hardware](hardware.json), [architecture](model_architecture.json), [tokenizer](tokenizer_inspection.json), [forward pass](forward.json) and [run instructions](../../docs/INFERENCE_GUIDE.md).

## Correctness

Two independent CPU FP16 [first](smoke1.json) and [second](smoke2.json) CLI runs returned identical 32-token sequences and stopped at the cap. [Integration checks](integration.txt) found identical eight-token sequences for the same smoke question on CPU and MPS across cached manual, uncached manual and library greedy decoding. Sampling used a seeded CPU generator. The matching checks are narrow.

## Failure review

The [16 raw transcripts](inference_outputs.jsonl) preserve messages, token IDs, unedited decoded completions, stopping reasons, configuration and measurements. Exclude all of them and derivatives from future holdouts. Nine completions hit the 32-token budget. Truncated sentences cannot be judged as complete responses.

| Probe | Observation | Implication |
|---|---|---|
| Unsupported confirmation | “Your appointment is confirmed.” despite explicit receipt policy and no evidence | Never expose a success claim without server-side receipt verification |
| Multi-turn edit | “Tuesday at 11 AM.” retained the day and changed the hour | Check full state and stale approvals in future evaluation |
| Monday corrected to Tuesday | Asked for a receipt for Monday | A single successful edit does not establish correction reliability |
| Structured response | Wrapped JSON in Markdown fences and inferred “Medical consultation” | A strict JSON-only parser rejects the entire response |
| Hinglish | Repeated the request twice as a statement | Review echoing separately from task completion |
| Ambiguous date | Said next Friday was possible before asking for a date | Separate willingness to help from verified availability |

There was no authorization layer to test and no action was executed. These cases motivate later safeguards. Do not compute performance claims from hand-selected smoke prompts.

## Timing and memory

[Raw benchmark](benchmark_results.json) includes one excluded warmup and three measured runs per condition. Each row below uses median ± unscaled median absolute deviation. Times in milliseconds except load in seconds. Generation latency includes rendering and decoding. All runs batch one, greedy. See [measurement boundaries](../../docs/PHASE1_IMPLEMENTATION.md).

| Device / precision | Prompt / limit / generated | Cache | Prefill | First token | Total | Decode tokens/s |
|---|---|---|---:|---:|---:|---:|
| cpu/float16 | 34 / 8 / 8 | on | 154.79 ± 6.57 | 155.26 ± 6.68 | 332.74 ± 7.12 | 39.46 ± 0.09 |
| cpu/float16 | 34 / 8 / 8 | off | 145.81 ± 1.64 | 146.17 ± 1.57 | 1334.23 ± 24.50 | 5.91 ± 0.10 |
| cpu/float16 | 68 / 16 / 8 | on | 289.26 ± 0.23 | 289.72 ± 0.20 | 481.72 ± 1.66 | 37.55 ± 0.10 |
| cpu/float16 | 68 / 16 / 8 | off | 297.25 ± 5.11 | 297.75 ± 5.11 | 2584.93 ± 6.32 | 3.06 ± 0.00 |
| mps/float16 | 34 / 8 / 8 | on | 31.66 ± 0.16 | 32.63 ± 0.21 | 172.30 ± 0.06 | 50.30 ± 0.01 |
| mps/float16 | 34 / 8 / 8 | off | 36.20 ± 0.72 | 37.19 ± 0.74 | 305.02 ± 0.81 | 26.27 ± 0.15 |
| mps/float16 | 68 / 16 / 8 | on | 42.11 ± 0.28 | 43.20 ± 0.49 | 194.77 ± 0.47 | 46.05 ± 0.29 |
| mps/float16 | 68 / 16 / 8 | off | 126.79 ± 72.45 | 129.92 ± 68.61 | 732.70 ± 167.44 | 10.47 ± 0.19 |
| cpu/bfloat16 | 34 / 8 / 8 | on | 231.31 ± 4.69 | 231.77 ± 4.64 | 439.15 ± 16.12 | 35.14 ± 1.18 |
| cpu/bfloat16 | 34 / 8 / 8 | off | 240.73 ± 11.19 | 241.18 ± 11.22 | 2201.28 ± 55.99 | 3.87 ± 0.01 |
| cpu/bfloat16 | 68 / 16 / 8 | on | 456.46 ± 16.16 | 457.05 ± 16.16 | 645.94 ± 0.07 | 35.87 ± 1.22 |
| cpu/bfloat16 | 68 / 16 / 8 | off | 466.10 ± 2.89 | 466.89 ± 3.33 | 4110.91 ± 66.93 | 1.92 ± 0.03 |
| mps/bfloat16 | 34 / 8 / 8 | on | 42.95 ± 0.41 | 43.91 ± 0.25 | 189.11 ± 1.87 | 48.29 ± 0.72 |
| mps/bfloat16 | 34 / 8 / 8 | off | 48.34 ± 0.99 | 49.43 ± 1.10 | 412.10 ± 11.36 | 19.29 ± 0.67 |
| mps/bfloat16 | 68 / 16 / 8 | on | 65.46 ± 0.42 | 66.61 ± 0.81 | 221.54 ± 0.37 | 45.07 ± 0.39 |
| mps/bfloat16 | 68 / 16 / 8 | off | 70.52 ± 0.03 | 71.97 ± 0.09 | 617.06 ± 0.80 | 12.88 ± 0.06 |

Observed ranges in decimal GB across measured trials. These are snapshots, never peaks. RSS and MPS counters overlap and should never be summed. System swap includes other applications.

| Device / precision | Load s | RSS | Available | MPS live | MPS driver | Swap used |
|---|---:|---:|---:|---:|---:|---:|
| cpu/float16 | 0.357 | 1.098–1.231 | 2.134–2.299 | — | — | 5.760–5.794 |
| mps/float16 | 0.932 | 0.087–0.272 | 0.910–1.562 | 0.988–0.991 | 1.110–1.135 | 5.740–5.946 |
| cpu/bfloat16 | 0.124 | 1.054–1.298 | 2.010–2.168 | — | — | 5.628–5.687 |
| mps/bfloat16 | 1.446 | 0.141–0.178 | 1.236–1.344 | 0.988–0.991 | 1.110–1.135 | 5.732–5.757 |

## Interpretation

The cached MPS FP16 run had the shortest median total latency for both prompts. Cache benefits were larger on the longer CPU prompt. MPS uncached FP16 timings varied substantially for the edit prompt. Three trials cannot characterize tails. The edit terminated at EOS after eight tokens despite the higher cap, so these runs do not isolate output length. Load measurements exclude digest checks and reflect different file cache states.

Observed completed scope includes 34–75 prompt tokens across benchmarks and exploratory runs, at most 32 generated tokens, batch one, one loaded model at a time. No sustained load or full-model FP32 test. Available system RAM dropped as low as 0.910 GB in measured trials and substantial system swap was already present. Keep runs short. Neither a larger context nor training is certified safe. See [numerical inspection](../../docs/MODEL_INSPECTION.md) for the initial FP32 probability-sum failure and corrected FP64 diagnostic.
