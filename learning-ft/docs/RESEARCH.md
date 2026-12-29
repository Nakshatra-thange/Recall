# Evidence and falsifiable claims

Can parameter-efficient adaptation close the receptionist performance gap to larger prompted models while lowering resource use? The studies below motivate tests. None measures this proposed corpus.

## Primary evidence

| Original work | Problem, mechanism and reported finding | Boundary and consequence for RECEPT |
|---|---|---|
| Vaswani et al., [Attention Is All You Need](https://arxiv.org/abs/1706.03762) | Sequential translation training limited parallelism. Multi-head scaled dot products with position information achieved strong translation results without recurrence. | Encoder-decoder translation differs from causal dialogue. Inspect causal masks and profile sequential decoding separately. |
| Hu et al., [LoRA](https://arxiv.org/abs/2106.09685) | Updating every weight is expensive. Frozen weights plus a rank-bounded product matched or beat full tuning in several studied settings with fewer updates. | Intrinsic rank can vary by layer and task. Compare ranks and projection coverage against full SFT. |
| Dettmers et al., [QLoRA](https://arxiv.org/abs/2305.14314) | Large frozen bases still consume memory. NF4, quantized scales and paged optimizers enabled adapter training even on a 65B model on one 48 GB GPU. | Kernel costs and unquantized embeddings change the small-model balance. Measure peaks and tokens per second separately. |
| Ouyang et al., [InstructGPT](https://arxiv.org/abs/2203.02155) | Next-token likelihood can miss intent. Demonstrations, a pairwise reward model and KL-regularized PPO improved human preferences, even for some smaller models versus larger GPT-3. | Raters and prompt distribution shape preference. Start with demonstrations and check backend truth independently. |
| Rafailov et al., [DPO](https://arxiv.org/abs/2305.18290) | Online reward optimization is complex. A logistic loss on reference-relative log odds achieved competitive preference results without a separate reward model. | Pair bias and length shortcuts persist. Match prompts, audit lengths and compare against continued SFT. |
| Schick et al., [Toolformer](https://arxiv.org/abs/2302.04761) | Tool annotation is costly. Sample calls and retain those reducing subsequent token loss. Tool-augmented models improved on multiple downstream tasks. | Predictive utility cannot authorize a write. Label abstention and evaluate execution. |
| Patil et al., [Gorilla](https://arxiv.org/abs/2305.15334) | API names and arguments drift. Retrieval-aware instruction tuning improved API selection and reduced hallucination on studied APIs, scored with structural matching. | A matching syntax tree can still target a stale slot. Freeze schemas and verify effects. |
| Hsieh et al., [Distilling Step-by-Step!](https://arxiv.org/abs/2305.02301) | Small students need supervision. Joint label and rationale losses reduced sample needs on studied reasoning datasets. | Teacher explanations can be wrong and are absent here. Test data efficiency with nested sets, reserve rationale supervision for a separate treatment. |
| Défossez et al., [Moshi](https://arxiv.org/abs/2410.00037) | Turn-based pipelines struggle with overlap. Joint autoregression over parallel audio streams and aligned text demonstrated low-latency full-duplex dialogue. | Codec timing differs from cascaded inference. Measure audible onset and barge-in directly. |
| Allal et al., [SmolLM2](https://arxiv.org/abs/2502.02737) | Small models face limited capacity. Staged changes to the training distribution and instruction tuning yielded competitive compact models. | Family results cannot establish Hindi ability at 360M. Slice by language and inspect token inflation. |
| Eric et al., [MultiWOZ 2.1](https://arxiv.org/abs/1907.01669) | Dialogue labels were inconsistent. Corrected slot annotations changed the state-tracking benchmark measured by joint goal accuracy. | Residual ambiguity remains. Replay each gold state and adjudicate corrections. |
| Yao et al., [τ-bench](https://arxiv.org/abs/2406.12045) | Single calls miss interaction failures. Simulated users, terminal database comparison and repeated-trial consistency exposed unreliable agents. | Simulated users can vary. Use scripted branches and score both final state and forbidden intermediate writes. |

## Model audit

Counts are stored tensor elements from Hugging Face safetensors metadata, counting tied embeddings once. Links select the inspected repository revisions. Read config.json and tokenizer_config.json at those revisions. All four report Apache-2.0 and BF16 weight storage. Verify notices again before redistribution. Dimensions are layers × hidden width × MLP width, then query/KV head counts and embedding rows.

| Checkpoint and role | Parameters | Dimensions | Configured positions |
|---|---:|---|---:|
| [Qwen2.5-0.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct/tree/7ae557604adf67be50417f59c2c2f167def9a775) primary | 494,032,768 | 24 × 896 × 4864, 14/2, 151936 | 32768 |
| [SmolLM2-360M-Instruct](https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct/tree/a10cc1512eabd3dde888204e902eca88bddb4951) optional lower bound | 361,821,120 | 32 × 960 × 2560, 15/5, 49152 | 8192 |
| [Qwen2.5-1.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct/tree/989aa7980e4cf806f80c7fef2b1adb7bc71aa306) scaling | 1,543,714,304 | 28 × 1536 × 8960, 12/2, 151936 | 32768 |
| [Qwen2.5-7B-Instruct](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct/tree/a09a35458c702b33eeacc393d103063234e8bc28) reference | 7,615,616,512 | 28 × 3584 × 18944, 28/4, 152064 | 32768 |

Qwen2 decoders use rotary positions, grouped queries, RMSNorm and gated MLPs. Only 7B here has untied output weights. Qwen2Tokenizer uses byte-level BPE. Its 131072 tokenizer limit does not extend the configured window. The [7B card](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct) describes extended context with YaRN. Disable extensions. The Qwen Jinja templates serialize tools and wrap calls in tool_call tags. This supports formatting, with reliability still unknown.

The [SmolLM2 card](https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct) and [source repository](https://github.com/huggingface/smollm) cover the smaller family. This tied Llama-style grouped-query decoder uses GPT2Tokenizer byte BPE with an 8192 limit. Its role loop lacks a dedicated tool-call branch. Use the same explicit JSON contract in message content for all arms. Both families delimit roles with im_start and im_end special tokens and use im_end as EOS. Test Unicode round trips, role injection, token counts by script and exact assistant prefixes before use.

Both architecture types admit causal-LM SFT and named linear adapters via Transformers and [PEFT](https://huggingface.co/docs/peft/en/developer_guides/quantization). Check actual projection names, dtype support, frozen gradients and save/reload before claiming compatibility. No local execution verified. Retain Qwen for same-family scaling. Optional hosted reference deferred until a stable snapshot, data terms, spend cap and comparable schema are approved. Treat undisclosed internals as unknown.

## Hypotheses

Each row inherits frozen splits, simulator, scoring, inference limits and paired analysis from the [protocol](EXPERIMENT_PROTOCOL.md). T denotes task completion, J joint state accuracy, A exact tool arguments. Directional claims require interval support. Indeterminate results remain open.

| Claim and intervention | Outcomes and interpretation | Additional controls and threats |
|---|---|---|
| H1 E3 versus E0, add supervised adaptation | Positive T difference supports improvement. Inspect A and safety. | Same 0.5B revision and zero-demo prompt. Template familiarity may mimic transfer. |
| H2 E3 versus E2, constrain updates | T and A noninferior plus fewer trainable elements and lower peak bytes support competitiveness. | Match tokens, precision and tuning allowance. Optimizer settings can favor one arm. |
| H3 E4 versus E3, quantize base | Lower peak bytes supports memory claim. Report T and token rate deltas independently. | Same targets, rank, GPU and optimizer. Kernel workspaces can reverse savings. |
| H4 E5, raise rank | Earlier positive T gain then negligible later gains supports saturation. Flat throughout gives no evidence of initial benefit. | Fix alpha/r and steps. Parameter budget grows with rank. |
| H5 E6, expand unique data | Positive gains with declining T gain per added example support diminishing returns. | Stratify families and compare equal tokens too. Repetition and difficulty mix confound. |
| H6 E10, change size and specialization | Require T and A noninferiority to 7B and separately lower inference memory and cost per success for the combined claim. | Same schema and hardware. Include untuned 0.5B to expose size effects. |
| H7 E9, add preferences | Higher blinded preference and recovery with safety preserved supports both quality and reliability. | Common SFT parent and extra-token control. Length and annotator bias threaten validity. |
| H8 E11–12, change channel | Negative interaction of adaptation with voice on T or a supported ranking reversal shows transfer loss. | Same caller goals and voices. Endpointing, ASR and queue load can mask model effects. |
