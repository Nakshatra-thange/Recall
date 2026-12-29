# Compute feasibility

## Observed host

macOS 26.2 arm64, Apple M2 with 4 performance and 4 efficiency CPU cores, 10 GPU cores, Metal supported. 8 GB unified physical memory shared with macOS. vm_stat reported 4,068 free 16 KiB pages (about 64 MiB immediately free). Reclaimable cache and compression mean this is neither an allocation limit nor a reliable training budget. df reported 35 GiB available on the 460 GiB volume. Recheck memory pressure and disk before any load.

Active python3 is 3.12.10 without torch. Git, uv, pip3, Docker CLI, Node and pytest found on PATH, pytest in Miniforge. No ruff, mypy, nvcc or nvidia-smi on PATH. No local NVIDIA GPU identified. Metal is present, [PyTorch MPS](https://docs.pytorch.org/docs/stable/notes/mps.html) runtime availability and MLX execution remain untested. Sandbox DNS failed. Approved external HTTPS to Hugging Face returned 200 and public metadata was readable. Package downloads and cloud access were not tested.

## Analytical storage, decimal GB

For P stored elements, BF16 weights cost 2P bytes. Ideal packed four-bit payload costs P/2. One full mixed AdamW accounting uses 2P weights + 2P gradients + 4P master weights + 8P moments = 16P. Other optimizers and dtypes differ. These are component sums before activations.

| Model | BF16 | Ideal 4 bit | Full AdamW state |
|---|---:|---:|---:|
| Smol 360M | 0.724 | 0.181 | 5.79 |
| Qwen 0.5B | 0.988 | 0.247 | 7.90 |
| Qwen 1.5B | 3.087 | 0.772 | 24.70 |
| Qwen 7B | 15.231 | 3.808 | 121.85 |

For primary q/v rank 8, A=540672 trainable elements. Floating LoRA costs approximately 2P+16A = 0.997 GB persistent. QLoRA with tied embeddings E=151936×896 left in BF16 costs approximately 2E+0.5(P−E)+16A = 0.460 GB before scales, norms, biases, any FP32 upcasts and work buffers. Quantizing only some projections saves less.

At batch 1 and length 2048 a single BF16 logits tensor is about 0.622 GB, twice that in FP32. One saved BF16 residual per layer costs 0.088 GB across 24 layers. Explicit attention scores alone would add 2.82 GB across all layers at 14 heads if retained in BF16. MLP intermediates, loss buffers, gradients, CUDA context, allocator fragmentation and save-time copies vary. As an illustrative sensitivity, adding 2–6 GB of working space to the above states gives roughly 9.9–13.9 GB full, 3.0–7.0 GB LoRA and 2.5–6.5 GB QLoRA. This assumed allowance is neither a measured peak nor an upper bound. For inference add KV bytes ≈ 2×layers×batch×tokens×KV heads×head width×bytes per element (about 25 MB for this example), plus runtime buffers.

## Placement and stop rules

| Platform | Candidate work | Limit or check |
|---|---|---|
| Local CPU | Schema validation, scoring, tiny gradients, short 0.5B inference smoke | Start one request, 128-token input. Avoid sustained training and swap. |
| M2 MPS or MLX | Optional short inference and tiny floating adapter probe after device test | Verify actual placement and unsupported operations. MLX conversions are separate arms. No assumed CUDA [bitsandbytes support](https://huggingface.co/docs/bitsandbytes/en/installation) on Metal. |
| [T4 16 GB](https://www.nvidia.com/en-us/data-center/tesla-t4/) | Remote FP16 LoRA and NF4 pilot, conditional 0.5B full run | Use scaling and test kernels. 7B BF16 payload leaves little room. |
| [L4 24 GB](https://www.nvidia.com/en-us/data-center/l4/) | Preferred remote comparison host for BF16 0.5B arms and serial larger inference | Verify actual free bytes, BF16 and NF4 kernels. Full 1.5B exceeds this assumed state budget. |

No remote accelerator reserved. After approval start with microbatch one and 512 tokens, then 1024 and 2048, recording peak through optimizer and save. Require at least 20% free device headroom at target shape before scaling. If necessary enable activation checkpointing for all matched arms and repeat pilot. Keep OOM logs. Never compare different sequence caps as if controlled. Estimate GPU hours = measured training tokens / tokens per second / 3600 plus measured evaluation, startup and save overhead. A two-pass 2400-case run at the 2048 cap contains at most 9,830,400 unpadded input tokens. No runtime or price estimate without throughput or rate evidence. Budget disk for base, temporary and final saves and resume state before launch.

## Phase 1 update and future adapter options

The host observations above describe Phase 0. See [current probes](../reports/phase1/hardware.json) for the isolated Python environment. Apple Metal is accessible to PyTorch outside the sandbox. CPU and MPS passed small matrix multiply and softmax probes in FP32, FP16 and BF16. No backward pass was run. The available-memory floor is a stop rule, not a reservation.

| Future backend | Capabilities and memory | Consequences for comparison |
|---|---|---|
| PyTorch MPS | Native autograd where supported, floating LoRA on selected linear layers is a candidate. Unified memory competes with the OS. Test backward, checkpoint recomputation, optimizer state and dtype separately. | Closest local match to manual PyTorch loop. Reject silent CPU fallback and profile synchronized counters. No local NF4 claim. |
| [MLX LM](https://github.com/ml-explore/mlx-lm/blob/main/mlx_lm/LORA.md) | Apple-native lazy evaluation, floating adapters and quantized-base adaptation. Grouped low-bit weights use MLX formats. Force evaluation before timing and measure working set on shared memory. | Separate conversion, module selection and export checks needed. Do not equate MLX 4-bit training with bitsandbytes NF4. Pin conversion and compare token IDs and logits. Neither MLX nor MLX LM installed for this study. |
| CUDA PyTorch with [PEFT](https://huggingface.co/docs/peft/en/developer_guides/quantization) | Floating LoRA and NF4 with quantized scales via supported CUDA kernels. Separate VRAM budget and measurable device peaks. | Preferred for matched full, LoRA and QLoRA experiments. Pin GPU, driver, CUDA, torch, PEFT and bitsandbytes. Revalidate CPU-only Linux lock in a separately approved CUDA environment. |

Recommend local CPU for correctness and short MPS inference where measured. Prefer a single approved L4 for controlled training comparisons, conditional on pilot peaks and throughput. None of the training backends has been validated for training here.
