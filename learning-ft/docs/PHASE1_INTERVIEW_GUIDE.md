# Explaining the implementation

## What gets loaded?

The registry resolves an immutable repository revision to a local folder. A digest check catches changed bytes. Transformers reads config.json, constructs Qwen2ForCausalLM and maps safetensors names to parameters. The checkpoint is BF16 on disk. The loader requests a runtime dtype, switches to evaluation mode, freezes gradients and transfers the model to the selected device. Reading all file bytes for verification can warm the filesystem cache. Model load duration therefore differs from a cold download-to-first-answer measurement.

## Why can token counts differ?

The tokenizer maps byte sequences to subword IDs after normalization. Vocabulary entries span different lengths. The Hindi smoke sentence took 23 tokens and the English one took 5. Those costs affect prefill and context limits. Neither tells us whether the model understood the appointment. Role boundaries matter too. The template supplies the assistant prefix so the next ID continues the correct speaker.

## What is the model predicting?

An ID gathers a learned embedding. Rotary positions affect query and key comparisons. Causal attention reads only earlier and current positions. Residual paths and gated MLPs update each position. Final normalization and a projection through the tied vocabulary matrix produce unnormalized log scores. Position t predicts t+1. Only the last position predicts the first new token after the complete prompt.

## Why use softmax?

Greedy choice needs only the largest logit. Sampling requires nonnegative relative weights. Softmax exponentiates normalized log scores and makes their sum one, allowing a probability-mass cutoff for nucleus sampling. The implementation uses a CPU generator with a fixed seed. Temperature below one sharpens the distribution. Top-k limits candidate count and top-p limits cumulative mass. The boundary token is kept. Reproducibility is conditional on model, libraries, numerical kernels and hardware.

## What makes decoding expensive?

New output depends on the previous selection. Uncached generation recomputes previous positions. A KV cache stores projected keys and values for each layer, allowing the next query to attend to earlier positions without recomputing their hidden states. At two KV heads of width 64, 24 layers and two bytes per element the theoretical cache grows by 2 × 2 × 64 × 24 × 2 = 12,288 bytes per sequence token, excluding allocator overhead. Full attention to the prefix still grows with length.

## Why synchronize and measure multiple clocks?

The GPU queues work asynchronously. Waiting for completion prevents measuring only dispatch. Prefill processes an entire prompt. First-token time also includes formatting, tokenization, transfer and first selection. Later token throughput excludes the first token. A faster prefill need not imply faster sequential generation. CPU execution is the local reference. Metal uses a different kernel implementation while sharing physical RAM with the CPU. RSS, live MPS tensors and driver allocations can overlap. Snapshots can miss transient peaks.

## What does precision change?

FP16 and BF16 each use two bytes. BF16 has a wider exponent range and fewer fraction bits. A half-precision checkpoint conversion can change output rankings. A successful 2×2 tensor test is only a preliminary check. The model tests compare cached and uncached decoding and library generation for the same exact prompt on each available backend.

## How did the real model behave?

The [forward pass](../reports/phase1/forward.json) used batch 1 and 35 positions. The 896-wide hidden representation becomes a 151,936-wide vocabulary score vector at each position. The last logits for “As” and “I” differed by just .03125. Softmax assigned about 40.8% and 39.6% respectively. Greedy chose “As”. The model could easily sample another continuation.

In the FP16 pilot with a 34-token prompt, cached CPU prefill took a median 154.79 ms and TTFT 155.26 ms. The median total for eight tokens was 332.74 ms. Dividing by eight gives 41.59 ms, clearly different from measured TTFT. The same MPS case reached first token in 32.63 ms and finished in 172.30 ms. Cached MPS decode reached 50.30 tokens/s versus 26.27 uncached. These are three-trial medians on one machine. They exclude audio, cold model setup, network and tools.

The tied embedding uses 151936 × 896 parameters only once. All 494,032,768 frozen elements at two bytes each account for 988,065,536 bytes. MPS live tensor snapshots were close to this amount, while driver allocations were higher. Inference needs no optimizer state. These observations cannot predict whether training fits.
