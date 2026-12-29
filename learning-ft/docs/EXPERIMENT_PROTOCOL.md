# Controlled study plan

All settings are proposals. Freeze a dated manifest before confirmatory work. [H1–H8](RESEARCH.md) define interpretation and [scoring](EVALUATION.md) defines units. Primary superiority contrast is E3 minus E0 on interactive T for 0.5B. Co-primary endpoints for the separate competitiveness question are T and replay A versus prompted 7B. Report resource outcomes even when quality fails.

## Shared conditions

- Lock revision, tokenizer, prompt bytes, tool order, policy, clock, fault schedule, deadlines, caller branches and split hashes. Greedy decoding, batch one, no sampling or repair, one JSON decision, EOS or 256 generated tokens. Common 2048-token total window including generation. Same semantic history across tokenizers. Record token lengths. No hidden truncation. Keep native-tool and constrained decoding diagnostics separate.
- Cap at 12 caller turns, 8 tools per episode, 16 graph steps per caller turn, one retry per transient error, 5 s per tool, 30 s per decision and 180 s per episode. Use identical serving hardware, dtype and runtime where possible. Disclose exceptions as separate comparisons. Failures stay in assigned denominators. Stop an unsafe run and mark incomplete coverage, never rank it as complete.
- Start with 0.5B, AdamW (β₁=.9, β₂=.999, ε=1e−8, decay=.01 excluding bias and norms), clip norm 1, 5% linear warmup then linear decay, effective batch 16, microbatch 1, two epochs. Default LoRA q_proj and v_proj, r=8, α=16, dropout .05, no trainable bias. Start adapter LR 2e−4 and full LR 2e−5. Different initial rates reflect different parameterizations. Give each equal validation search allowance and include shared-rate sensitivity if feasible.
- One feasibility pilot with seed 17, 100 grouped training examples and 30 stratified validation episodes. Test rendering, loss decrease on a tiny repeated batch, save/reload, peak through optimizer step, speed and projected total time. Pilot data never enters test. Stop for nonfinite loss, mask errors, safety breach, OOM or missing reproducibility. Fix on development only and version changes. Project runtime from measured tokens/s and authorize budget before expanding.
- For fixed data, use identical ordered examples, number of passes and masks except the factor varied. For fixed token exposure, repeat or stop at a common processed-token cap from the smallest feasible arm, record actual final complete updates and supervised counts. Tokens do not equal compute. Separately compare checkpoints at a common GPU-second cap on identical hardware including optimizer time. Freeze cap from pilot before comparison. Record achieved steps, examples and any rounding. No Cartesian sweep.

## Run order

| ID | Intervention and comparator | Decision |
|---|---|---|
| E0 | Frozen 0.5B instruction checkpoint, no demonstrations | Establish replay and rollout errors by family |
| E1 | Add two fixed training-only demonstrations, one clarification and one call | Compare E0 and report prompt overhead and overflows |
| E2 | Full SFT on the same 0.5B checkpoint | Conditional on measured headroom, otherwise H2 stays unanswered |
| E3 | Default LoRA SFT, same zero-demo interface | Pilot before E2. Anchor H1 and later ablations |
| E4 | E3 with NF4, double quantization and same floating compute dtype | Hold optimizer and checkpointing fixed. Report paging separately |
| E5 | r=4,8,16,32 with α=2r | Compare adjacent ranks with other settings frozen |
| E6 | Nested 100, 500, 1000 and all train examples | Freeze stratified deterministic ordering per seed, keep siblings in train. Compare fixed passes and fixed tokens |
| E7 | Validation LR at 0.5×, 1×, 2× default, then epochs 1, 2, 3 at selected rate | Inspect forgetting and overfit. Freeze schedule horizon per run |
| E8 | q/v versus q/k/v/o versus attention plus gate/up/down | Hold rank fixed, add nearest matched parameter budget sensitivity |
| E9 | Selected SFT versus same parent plus DPO, plus continued chosen-only SFT | Train-only audited pairs, frozen parent reference, β=.1, one pass, LR 5e−6. Match extra processed tokens where possible |
| E10 | Selected small model versus E0/E1 on 1.5B and 7B | Primary larger comparator 7B E0. Include optional SmolLM2 and approved API separately |
| E11 | Clean versus scripted ASR errors for E0 and selected adapter | Seed substitutions of dates, deletions and transliteration at 5% and 15% target word edit rates. Preserve intended gold, report realized rate |
| E12 | Paired text and streamed audio for same E11 models | Fix ASR, TTS, recordings, playback load and overlap schedule. Compare actual ASR transcripts replayed as text to isolate transport effects |

Use validation-only baselines in Phase 3, E3 in 5, E2/E4 in 6. In 7 prioritize E7 if unstable, E5/E8 for underfitting and E6 for data dependence. Run E9 only with adjudicated same-prefix pairs (e.g. verify receipt versus assert success). Exclude ambiguous pairs. Log skipped arms and unanswered hypotheses. Develop E10–12 on validation before final lock. Choose safe candidates by validation T then A then lower serving time. Freeze all finalists, prompts, analysis code and exclusions before opening test once in Phase 9. No retuning after test. Challenge is a separate stress report.

## Inference about effects

Use training seeds 17, 29 and 43 for selected comparisons, pairing data orders, fixture IDs and corruption schedules across arms. Repeat timing runs three times in randomized order. Do not count identical greedy replays as independent evidence. Report per-seed results and range. Single-run pilots are descriptive.

For each difference resample independent lineage groups with replacement 10,000 times (analysis seed 101), preserving paired arms, languages, all turns and nested variants. Recompute ratios and average differences across seeds. Give percentile 95% intervals conditional on trained seeds and a sensitivity resampling seed pairs. Three seeds poorly characterize initialization variance. For binary T use paired group-level label swaps under exchangeability, exact enumeration when small or 10,000 random swaps with add-one correction. McNemar exact is appropriate only for one independent pair per group. Apply Holm correction within predeclared secondary families at .05. Show raw effects and adjusted tests. Sparse safety events need counts and group-level upper bounds even with zero events.

Proposed decision tolerance is 2 percentage points for T and A, a design choice requiring stakeholder sign-off before lock, never a predicted gain. Require both lower 95% bounds above −.02 for noninferiority and no safety gate failure. Superiority requires a positive lower bound and applicable test rejection. Saturation requires all later adjacent intervals inside ±.02 after an earlier supported gain. For H5 compare adjacent slopes ΔT/ΔN. For H8 estimate (adapted−base)voice − (adapted−base)text. Treat wide intervals as inconclusive. Estimate precision from validation group counts and discordance before freeze. A nominal 300 test cases may be inadequate for tight margins. Expand independent groups before lock or leave claims unresolved.

## Version 2.1 dependence analysis

Report conversation micro and equal-group, parent and family macro means alongside language slices. For uncertainty use complete continuation parents as the primary resampling unit and groups as sensitivity. Match model pairs by conversation before drawing clusters. Report seed, repetitions, cluster counts, weighting and degeneracy. Keep challenge separate. With 20 test parents treat intervals as exploratory. Preserve existing acceptance margins. See [methods and controls](../reports/phase2_amendment01/REPORT.md).
