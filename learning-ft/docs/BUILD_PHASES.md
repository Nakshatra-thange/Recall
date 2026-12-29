# Ten-phase roadmap

Each phase requires explicit approval and evidence from the preceding gate. Commands after Phase 0 are proposed future interfaces. For code phases also run uv run pytest -q, uv run ruff format --check ., uv run ruff check . and uv run mypy src tests in the isolated project. Keep CI offline with tiny fixtures. Record real-model integration separately. Failed mandatory checks, missing approvals or missing manifests block advancement.

## Phase 0: Research, architecture and project understanding

- Start from the brief, repository inspection and public evidence. Produce twelve Markdown files, eight hypotheses, thirteen experiment designs and seven diagrams.
- Check individual files and links, then cross-check dimensions, split arithmetic, phases, safety and diagrams together. Use the [progress log](PROGRESS.md) commands and git status --short -- . on CPU.
- Exit with all required topics covered, unknowns labeled and no implementation or paid activity. Broken references or unsupported claims block sign-off.

## Phase 1: Environment and inference infrastructure

- Given approved model revision and disk budget, isolate Python, lock dependencies, add exclusions, placeholder configuration, offline CI, model registry and bounded text inference CLI.
- Test revision resolution, token boundaries, EOS and generation caps. Run uv run pytest tests/inference and uv run recept infer --smoke --device cpu twice on the pinned 0.5B model.
- Require reproducible greedy token IDs and a device, timing and memory manifest. CPU first, optional MPS. Block on missing real inference, swap pressure, unexpected downloads or template drift.

## Phase 2: Dataset engineering

- Given working tokenizer and reviewed policy, build typed schemas, simulator, generation, reviewer workflow, split manifests and sealed challenge. CPU and bilingual reviewer time.
- Test bad roles, masks, stale consent and atomic replay. Run uv run pytest tests/datasets tests/backend and uv run recept data audit to replay the full synthetic corpus.
- Require documented counts near 3000 plus independent 150, every accepted trace valid, zero known leaks and no unresolved reviews. Block on ambiguous labels or exposed holdouts.

## Phase 3: Baseline models and evaluation framework

- Given frozen splits, implement replay, bounded graph, scripted interaction, scoring and validation E0/E1 reports. CPU fixtures plus measured 0.5B inference budget.
- Run uv run pytest tests/evaluation and uv run recept evaluate --arms E0,E1 --split validation. Check hand-counted metrics and end-to-end receipt traces.
- Require exact fixture counts, all cases accounted for and reproducible baseline manifests. Block on scorer drift, nondeterministic fixtures or enforcement failure. Low raw scores remain evidence.

## Phase 4: PyTorch training from scratch

- Given verified masks, implement a manual optimization loop from primitives, tiny decoder exercise, Trainer parity harness and resumable checkpoint. No large-scale pretraining. CPU tiny tensors.
- Run uv run pytest tests/training and uv run recept train --tiny --resume-check. Test causal independence, finite differences, accumulation and interrupted versus continuous runs.
- Require declining repeated-batch loss, FP64 gradient and one-step parity within absolute 1e−6 and deterministic resume on CPU. Shift errors, RNG drift or NaNs block progress.

## Phase 5: Supervised fine-tuning with LoRA

- Given training parity and approved budget, implement adapter targeting, E3 pilot, checkpoint reload and validation report. Prefer one T4 or L4.
- Run uv run pytest tests/adapters and uv run recept experiment E3 --pilot. Test initialization equivalence, frozen gradients and end-to-end reload.
- Require 540672 trainable q/v parameters at rank 8 on primary, unchanged base, matching greedy actions after reload, measured headroom and recorded validation outcomes. Block on memory or safety failures. Improvement is optional.

## Phase 6: QLoRA and full fine-tuning comparison

- Given measured E3 cost, verify CUDA kernels, run E4 and conditional E2 with matched E3. Deliver resource and quality comparison. Prefer L4, serial runs.
- Run uv run pytest tests/quantization and uv run recept experiment E4 --pilot then uv run recept experiment E2 --pilot only with headroom. Test quantized layer inventory, finite updates and restored inference.
- Require measured E4/E3 on comparable hardware. An infeasible E2 needs documented exclusion and unresolved H2. Missing NF4 support, unmatched settings or hidden OOM blocks comparison.

## Phase 7: Ablation studies and preference optimization

- Given validation diagnostics and compute cap, execute selected E5–E10, audit preference pairs and freeze shortlist. Budget serial GPU runs from pilot throughput and human review time.
- Run uv run pytest tests/experiments and uv run recept study --split validation. Check subset nesting, rank counts, DPO sign and equal-policy loss. Replay chosen manifests.
- Require control and treatment traces for each reported contrast, validation-only selection and documented skipped arms. Block on pair contamination, test access or missing reference identity.

## Phase 8: Real-time voice integration

- Given frozen text candidates, integrate cascaded providers, cancellation and timestamps for E11/E12. Use consented or synthetic audio, CPU playback and approved inference host.
- Run uv run pytest tests/voice and uv run recept voice evaluate --split validation. Test clock ordering and late chunks. Replay actual streaming ASR, model and TTS with interruptions.
- Require paired clean/noisy/audio traces, measured onset and cancellation distributions and zero duplicate effects. Mock-only measurements, missing timebase or stale playback block voice claims.

## Phase 9: Final evaluation, research report and release

- Given signed analysis lock, verified sealed hashes and approved resources, run frozen finalists once on test and challenge. Budget paired GPU inference, audio replay, CPU statistics and reviewer time.
- Run uv run pytest tests/reporting and uv run recept evaluate --locked followed by uv run recept report --verify. Test bootstrap determinism and rebuild tables from immutable traces.
- Require every assigned trial accounted for, independent report regeneration, uncertainty, negative findings, licenses and redaction audit. Leakage invalidates affected claims. Unsafe behavior blocks model release. Publish only with explicit approval.
