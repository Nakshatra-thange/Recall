# Architecture decision records

Phase 0 design choices, pending implementation validation. Revisit only through a dated amendment with evidence and affected run IDs.

| ID | Problem and choice | Alternative deferred and consequence | Revisit trigger |
|---|---|---|---|
| 01 | Keep RECEPT isolated in learning-ft with its own future lock | Reusing parent travel state would couple two studies. Independent environments cost disk. | Shared components pass independent contract tests |
| 02 | Start with 0.5B Qwen and same-family size controls | Swapping to newer releases adds tokenizer and training confounds. Existing Hindi coverage uncertain. | Measured token inflation or unsupported kernels |
| 03 | Use explicit common JSON and score raw output before enforcement | Native calls or grammar constraints could improve syntax while obscuring model errors. Common format may penalize native models. | Separate constrained decoding experiment |
| 04 | Script caller and simulator, require exact authorization and ledger | Live APIs and model-only confirmations lose reproducibility or safety. Synthetic behavior limits generalization. | Independently reviewed challenge failures |
| 05 | Manual PyTorch and Trainer share tensors and checkpoints | Trainer alone hides loss and accumulation details. Two engines need parity tests. | Divergent gradients halt comparison |
| 06 | Floating LoRA first, conditional CUDA NF4 and full SFT | Assuming 4-bit always wins ignores kernels and embeddings. Some hypotheses may remain unresolved. | Pilot peak and throughput measurements |
| 07 | Split by lineage and seal a separate challenge | Random rows improve balance but leak paraphrases. Grouping reduces statistical power. | Pre-lock precision audit |
| 08 | LangGraph for bounded dialogue, cascade outside it | Native speech combines acoustic and reasoning errors. Cascade adds endpoint delay. | Measured overlap and timing failures |
| 09 | Local immutable manifests and artifacts first | A hosted tracker or orchestration service adds cost and retention exposure. Local runs need explicit backup. | Multi-worker coordination becomes necessary |

## Phase 1 implementation decisions

| ID | Decision and rationale | Trade-off |
|---|---|---|
| 10 | Use pinned local safetensors and integrity manifest. Larger entries are descriptive only. | Cold verification adds I/O outside the model loading timer. |
| 11 | Use explicit FP16 as the default for the 8 GB host and CPU as the reference device. Probe devices and compare dtypes separately. | Lower memory, possible rounding differences. FP32 matrix checks do not establish full FP32 feasibility. |
| 12 | Use a manual inference loop and native library generation as an independent parity check. | Token synchronization measures first-token timing but limits throughput. |
| 13 | Keep exploratory outputs quarantined. Preserve H1–H8, grouped splits and independent challenge requirements. | Two percentage points remains provisional. Analyze precision before test lock. Expensive ablations depend on pilot evidence and compute approval. |

## Phase 2 engineering decisions

| ID | Adopted approach | Cost or limitation |
|---|---|---|
| 14 | Keep the simulator in memory per fixture. Authorization and idempotency live outside the wire format. | Tests replay and ownership, not crash durability or simultaneous production writes. |
| 15 | Hold out complete opening patterns after rotating allocations showed near collisions. | All outcome families remain available. Opening style is confounded with split. Expand independently authored paths before confirmatory use. |
| 16 | Use the common JSON object in native role formatting. Combine retry speech with its call. | JSON adds substantial token overhead. A future runner must use the identical projection. |
| 17 | Prefer complete examples through 2048 over slicing at 1024. | Preserves Hindi and recovery cases. Requires a later device pilot. |
| 18 | Keep challenge paths separately authored with shared surfaces and collect a pending panel of 150. | No blinded author or bilingual approval. The current test cannot support a two-point claim. |

## Amendment 01 · Dataset 2.1

Separate authored programs, rendered variants, replay-derived fingerprints and statistical analysis in recept.diversity. Reuse the simulator and validator to maintain the v2 safety contract. Reject opening-only partitioning because it leaked complete continuations. Holding out whole action routes trades finer split balance for stronger separation and fewer independent units. [Design and evidence](amendments/PHASE2_AMENDMENT_01.md).

## Amendment 02A

Use deterministic structural checks and blinded-to-flags training review. The small local model lacks calibrated multilingual judgment here. Keep exported ratings separate from predictions. The approved v2 audit hashes every file below data, so place review files in a separate ignored directory with a directory symlink at the requested path. This preserves the original verifier and requires symlink support. No remediation before feedback.
