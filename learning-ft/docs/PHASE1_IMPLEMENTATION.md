# Phase 1 engineering notes

The implemented path is text-only. The training, graph, validation, voice and dataset components in the [architecture](ARCHITECTURE.md) remain proposals. See the [run guide](INFERENCE_GUIDE.md) and [measurements](../reports/phase1/REPORT.md).

## Boundaries

- src/recept/hardware probes backends using a known matrix product and softmax against FP32 values. Device synchronization is explicit. Swap telemetry can be absent under OS restrictions.
- src/recept/models validates registry metadata and file hashes before loading a local safetensors checkpoint using the built-in Qwen2 implementation. No remote Python execution. The tokenizer and model share a revision. Loading time includes model construction, dtype conversion and device transfer including synchronization, excluding file verification, tokenizer, imports and a separate precision probe. Mapped pages may fault in later.
- src/recept/inference renders messages with the native template once, tokenizes without adding special tokens again, and rejects reserved delimiters in untrusted content. The engine does no tool dispatch. JSON is ordinary generated text. The separate native tool demonstration passes a function schema only to the tokenizer.
- scripts/inspect_phase1.py captures full logits and selected hidden-state shapes for one small forward pass. Ordinary generation requests logits_to_keep=1 to avoid a full prompt-by-vocabulary tensor. eval disables dropout and inference_mode suppresses gradient tracking. All parameters are explicitly frozen.
- scripts/experiments.py stores synthetic smoke inputs and unedited generated text and IDs. Exclude these cases and derivatives from future holdouts. Tests use separate real-model markers. The GitHub Actions definition is scoped to this folder and will only be auto-discovered if RECEPT is a repository root. The parent workflows were left untouched.

## Decoding and controls

The manual loop uses argmax by default. For sampling, move the final score vector to CPU FP32, divide by positive temperature, order by score, retain at most k when enabled, renormalize, keep the smallest probability prefix reaching p, and renormalize again. A seeded CPU generator draws one index. This explicit host operation affects sampling time. Greedy benchmarks do not use it.

With caching, feed only the next selected ID and the growing attention mask with past_key_values. Without caching, feed the entire extended sequence each step. Both include the terminating token in counts. Compare against [Transformers generation](https://huggingface.co/docs/transformers/v4.57.3/en/main_classes/text_generation) using an explicit new GenerationConfig. The checkpoint normally enables sampling with temperature .7, top-k 20, top-p .8 and repetition penalty 1.1. The parity test disables sampling and sets penalty 1. Floating point order can change close decisions. Record discrepancies by token and device.

## Timing definitions

perf_counter measures synchronized wall time. TTFT begins before rendering and ends at the first selected token. Prefill spans the first model forward pass. Total latency ends after decoding text. Decode rate equals (N−1)/(last token timestamp−first token timestamp) and is undefined for a single token. End-to-end throughput uses N/total time. Host overhead, mask growth, periodic memory checks and synchronization remain included. No streamed network latency is implied.

One warmup and three sequential measured runs per shape/cache/precision provide median, raw min/max and unscaled median absolute deviation. This deliberately short Phase 1 pilot differs from the five-warmup final study. Prompts and limits vary together across the two workloads, so compare cache on/off within each workload. RSS, available system bytes and [MPS tensor and driver counters](https://docs.pytorch.org/docs/2.8/mps.html) are snapshots at the end of generation with the cache still referenced. Never add unified memory counters or label them peaks. Swap is system-wide.
