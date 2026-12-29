# Qwen2.5-0.5B-Instruct inspection

The [registry](../configs/models/registry.json) specifies the exact commit for model and tokenizer. The [file manifest](../configs/models/sha256.json) covers seven files. The tokenizer is loaded from local revision 7ae557604adf67be50417f59c2c2f167def9a775.

## Token boundary evidence

See [all 16 records](../reports/phase1/tokenizer_inspection.json) for text, byte-level BPE token strings, IDs, masks, special IDs and decoded values. The tokenizer has no automatic BOS token configured. The model configuration lists 151643 as BOS. The tokenizer uses that ID for padding and 151645 for EOS. Native chat messages begin with 151644 and close with 151645. The generation configuration stops on either 151645 or 151643.

| Example | Tokens |
|---|---:|
| Book an appointment tomorrow. | 5 |
| कल अपॉइंटमेंट बुक करें। | 23 |
| Kal appointment book karein. | 7 |
| कल appointment book kar do. | 7 |
| Ananya Iyer, Aarav Shah | 9 |
| 2027-01-05 | 10 |
| 09:30 IST | 6 |
| Fictional phone number | 15 |
| Receptionist terminology | 6 |
| JSON lookup call | 20 |

Different segmentations consume different context budgets. These examples do not establish comprehension differences. Decomposed e plus combining acute accent in Café and its NFC counterpart both yielded [34, 2577, 963] and decoded to NFC. Preserve original text and offsets before normalization. Individual byte tokens can look garbled even when the complete sequence decodes correctly.

The bare question “Is Tuesday free?” consumes 4 tokens. A system instruction, native chat delimiters and open assistant prefix expand it to 23. The two-user-turn example takes 39. Injecting one lookup schema into the native tool template takes 152. The template includes tools and tool_call tags. This verifies schema serialization only. The common JSON experiment remains separate. Compare apply_chat_template(tokenize=True) with rendering followed by add_special_tokens=False. Duplicated prefixes would shift every position.

## Loaded model

The [architecture dump](../reports/phase1/model_architecture.json) records 494,032,768 unique parameters. All are frozen for inference. The tied input and output matrix has shape [151936, 896]. The 24 decoder blocks have 14 query heads, 2 KV heads, head width 64 and intermediate width 4864. There are 49 RMSNorm modules including the final one.

The 168 inspected projections use input → output dimensions. Each block has Q and O 896 → 896, K and V 896 → 128, gate and up 896 → 4864, down 4864 → 896. Sum r × (input + output) for the selected modules with no bias training.

| Rank | Q,V | All attention | Attention and MLP |
|---:|---:|---:|---:|
| 4 | 270,336 | 540,672 | 2,199,552 |
| 8 | 540,672 | 1,081,344 | 4,399,104 |
| 16 | 1,081,344 | 2,162,688 | 8,798,208 |
| 32 | 2,162,688 | 4,325,376 | 17,596,416 |

Phase 0's rank-8 estimate holds exactly. The numbers above are hypothetical trainable counts based on measured shapes. No adapter exists.

## Forward pass

“What time is my appointment?” rendered as a one-turn chat gave IDs and mask [1, 35], embedding and sampled hidden states [1, 35, 896] and logits [1, 35, 151936]. The [forward report](../reports/phase1/forward.json) includes per-position probability sums and ten next-token candidates. CPU FP16 produced logit 20.953125 for “As” (ID 2121, probability .40804) and 20.921875 for “I” (ID 40, .39549). Greedy picks “As”. These probabilities describe a continuation of the prompt and cannot establish appointment status.

The initial [FP32 softmax](../reports/phase1/forward_fp32_softmax.json) had maximum row-sum error 0.00021768, above the 0.0001 report check. Recomputing the educational softmax in FP64 on CPU reduced that error to 1.30 × 10⁻¹³ or less. The FP16 forward and greedy selection were unchanged. Sampling still uses FP32 weights with multinomial normalization.
