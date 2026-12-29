# From transcript to adapter update

## One forward pass

Let B be microbatch size, T sequence length, V output vocabulary width, d hidden width and f MLP width. A tokenizer encodes text as subword IDs. Two spellings or scripts can consume different T for the same meaning. An embedding lookup gathers rows of E ∈ ℝ^(V×d) into X ∈ ℝ^(B×T×d). Padded vocabulary rows may have no corresponding ordinary token. Tied output projection reuses E.

For Qwen 0.5B, d=896, f=4864, 14 query heads and 2 key/value heads of width 64. Normalize each token with RMSNorm(x)=g⊙x/√(mean(x²)+ε). For U=RMSNorm(X), form Q=UWq, K=UWk, Vh=UWv, omitting biases for clarity. Projection widths are 896, 128 and 128. Reshape Q to [B,14,T,64], K and Vh to [B,2,T,64]. Rotary position encoding rotates pairs of Q and K coordinates by position-dependent angles so dot products depend on relative displacement. Seven query heads share each key/value head.

For a head, queries specify what to retrieve, keys determine compatibility and values supply content.

```text
S = Q Kᵀ / √64 + M                  [B,T,T] per head
P = softmax(S, last axis)
H = P Vh                             [B,T,64]
Y = X + concat(heads) Wo
Z = RMSNorm(Y)
Xnext = Y + (SiLU(Z Wgate) ⊙ Z Wup) Wdown
```

M is zero for allowed keys and negative infinity for future or padding keys. Scaling controls dot-product variance. Scores [0, ln 2, masked] yield weights [1/3, 2/3, 0]. Values [3, 6, 99] yield 5. Attention mixes positions. The two d×f projections and f×d down projection transform features independently per position. Residual additions preserve an identity gradient path. Repeat 24 blocks and apply final normalization. Training can process known positions together. Generation appends one sampled or greedy token at a time, caching prior K,V to avoid recomputation.

## What receives gradient?

Final hidden states times the output matrix give logits [B,T,V]. For logits z, pᵢ=exp(zᵢ−max z)/Σⱼexp(zⱼ−max z). Teacher forcing supplies the gold prefix even where inference might have made an error. With token IDs x and binary target mask m,

```text
L = −Σ(b,t≥1) m[b,t] log p[b,t−1,x[b,t]] / Σ(b,t≥1) m[b,t]
∂L/∂z = (p − one_hot(target)) / number_of_targets   for each scored row
```

For two assistant targets with probabilities .8 and .5 the mean is about .458 nats. A masked user token adds no direct loss but its representation influences later predictions through attention. Causal masking blocks future information. Loss masking selects supervision. Reject an empty denominator. See the [boundary example](DATASET_DESIGN.md).

Autograd records forward operations and saved tensors. Reverse-mode differentiation propagates vector-Jacobian products by the chain rule, summing all paths to shared parameters. For Y=XW and upstream G, gradients are XᵀG for W and GWᵀ for X after flattening batch and time. Freezing W removes its update while preserving upstream flow. Check tiny FP64 gradients against centered finite differences with dropout off.

## Optimization and generalization

Gradient descent subtracts ηg. AdamW tracks first and second moments from zero, corrects startup bias and decouples weight decay from adaptive scaling.

```text
mₜ = β₁mₜ₋₁ + (1−β₁)gₜ
vₜ = β₂vₜ₋₁ + (1−β₂)gₜ²
m̂ = mₜ/(1−β₁ᵗ)     v̂ = vₜ/(1−β₂ᵗ)
θₜ = (1−ηₜλ)θₜ₋₁ − ηₜ m̂/(√v̂+ε)
```

Warm up linearly to peak η then decay to zero over optimizer updates. Accumulate summed losses over microbatches and divide gradients by total supervised tokens before clipping. Equal averaging of short and long microbatch means biases the update. Batch 2 × 8 accumulation steps × 1 worker gives 16 sequences per full update. Clear gradients after stepping. Step the schedule only on successful updates.

Autocast uses lower precision for suitable matrix products and higher precision for sensitive operations. FP16 may need dynamic loss scaling and unscaling before clipping. BF16 has wider exponent range. Gradient checkpointing stores selected activations and recomputes others during backward, trading compute for memory. Preserve RNG for recomputed dropout.

Falling training loss with worsening held-out loss suggests overfitting. Degradation on a frozen general instruction probe suggests catastrophic forgetting even if task scores rise. Compare against the original base, select epochs on validation and inspect per-language errors.

## Which weights move?

Full SFT updates all parameters. For column input x and frozen W ∈ ℝ^(o×i), standard LoRA uses

```text
y = Wx + (α/r) B A dropout(x)
A: r×i       B: o×r       rank(BA) ≤ r
```

Initialize A randomly and B at zero so the first forward pass matches the base. B can receive a gradient immediately while A initially receives zero from this branch. Rank bounds independent update directions. Alpha controls scale and dropout randomly suppresses branch inputs during training. A 896×896 query at rank 8 adds 14,336 parameters versus 802,816 dense. A 128×896 value adds 8,192. Across 24 layers these total 540,672. Adding key, output or MLP projections changes both location and capacity.

QLoRA stores selected frozen weight blocks as indices into a 16-level NF4 codebook designed for approximately normal weights. Divide by a block scale, round to the nearest level and multiply decoded levels by the scale for computation. Double quantization compresses scales. Errors are fixed in the base. Gradients flow through the dequantized computation to floating adapters. Metadata, untouched layers and temporary buffers remain. Paging optimizer state can add transfer stalls.

## Preference stage and persistence

For prompt x, preferred completion w and rejected l, let s(y)=Σₜ log πθ(yₜ|x,y<ₜ)−Σₜ log πref(yₜ|x,y<ₜ). DPO minimizes −log σ(β[s(w)−s(l)]) against a frozen SFT reference. The margin compares changes in relative probability. Equal policies give ln 2. Positive β scales the margin. Sum only completion log probabilities including termination. Check length bias and reference identity. A preferred sentence can still assert a false booking.

A training checkpoint stores model or adapter, immutable base ID, optimizer, scheduler, scaler, RNGs, sampler cursor and step at an update boundary. An inference adapter alone cannot resume optimization. With dropout disabled merge W′=W+(α/r)BA in floating precision on the exact training base, then compare logits and decoded actions. Dequantizing, merging and requantizing can change predictions. Preserve the original adapter and evaluate each export separately.
