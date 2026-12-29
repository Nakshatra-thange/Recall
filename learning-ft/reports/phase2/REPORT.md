# Phase 2 acceptance audit

**Engineering complete. Language and final dataset approval pending.** No training, paid services, real bookings, test predictions or baseline evaluation. See the [Phase 1 retrospective](../../docs/PHASE1_AUDIT.md), [dataset card](../../docs/DATASET_CARD.md), [implementation](../../docs/PHASE2_IMPLEMENTATION.md) and [review instructions](../../docs/DATASET_GENERATION_GUIDE.md).

## Evidence

| Gate | Observed result |
|---|---|
| Schema and simulator | Version 2.0, seven typed operations, isolated deterministic inventory, scoped consent, receipts and idempotent retries |
| Targets | 2400 train, 300 validation, 300 test and 150 separately scripted stress cases |
| Replay | [3150 passed, zero final rejections](validation_results.json). Two overflow records from a discarded design are [preserved](pilot/overflow.jsonl). |
| Groups | [210 distinct event paths](leakage_analysis.json), zero detected cross-split group, exact, normalized, event, delexicalized or ≥0.8 near matches |
| Masking | [Three train examples](loss_mask_examples.json) with IDs, labels and attention. Actual template and inference prefix parity passed. |
| Reproduction | [Two seed-17 builds](reproducibility.json) matched across eleven data artifacts, manifest bytes and six summary files |
| Review | [150 training records](../../data/review/sample.csv) with blank scores and pending status |
| Regression | 41 fast and 23 integration tests passed. Ruff format, lint, mypy and original Phase 1 checks passed. |

## Exposure

[Counts](dataset_statistics.json) distinguish 40500 main messages and 18750 assistant decisions from 3000 main conversations. The additional challenge contributes 2610 messages and 1230 decisions. There are 20 main families × 150 conversations each and 10 compound stress programs × 15 variants. The main scripts comprise 1500 English, 600 Devanagari Hindi, 700 code-switched and 200 Roman Hindi. The latter two share the mixed collection bucket.

| Calls including retries | Main | Challenge |
|---|---:|---:|
| list_services | 600 | 15 |
| check_availability | 4200 | 285 |
| create_booking | 1950 | 90 |
| lookup_booking | 600 | 45 |
| reschedule_booking | 300 | 45 |
| cancel_booking | 150 | 15 |
| request_human_handoff | 150 | 30 |
| Total | 7950 | 525 |

A retry is another invocation and never counted as another successful effect. Terminal outcomes in the main corpus include 1200 created, 300 moved, 150 cancelled and 150 queued. The remainder are conflicts, validation errors, unknown references, declines, redirections or refusals.

## Sequence length

[Token distributions](token_statistics.json) use nearest-rank tail percentiles, arithmetic mean and midpoint median. They also include per-family and per-split distributions for both total and supervised lengths.

| Scope | Min | Mean | Median | P90 | P95 | P99 | Max | Total tokens | Supervised |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Training | 488 | 924.5 | 910.5 | 1300 | 1382 | 1624 | 1737 | 2218806 | 1282778 |
| Main | 488 | 921.0 | 900.5 | 1295 | 1370 | 1604 | 1737 | 2762974 | 1594458 |
| English main | 488 | 868.9 | 848 | 1223 | 1296 | 1387 | 1415 | 1303414 | 751486 |
| Mixed main | 488 | 894.8 | 883 | 1265 | 1317 | 1401 | 1455 | 805288 | 464868 |
| Hindi main | 594 | 1090.5 | 1058 | 1514 | 1604 | 1694 | 1737 | 654272 | 378104 |
| Challenge | 791 | 1194.7 | 1165.5 | 1532 | 1630 | 1866 | 1882 | 179210 | 106687 |
| Combined | 488 | 934.0 | 914 | 1306 | 1389 | 1630 | 1882 | 2942184 | 1701145 |

At 256, 512, 1024 and 2048 the combined fit rates are 0%, 2%, 64.25% and 100%. The corresponding training rates are 0%, 2.625%, 65.5% and 100%. Use 2048 as a ceiling with length buckets and dynamic padding after a memory pilot. This is coverage evidence only. It does not establish training feasibility on 8 GB. Test and challenge supervision counts describe gold annotations and must never enter optimization.

## Precision analysis before lock

[Design calculations](statistical_precision.json) use hypothetical success probabilities only. For independent Bernoulli trials the 95% Wilson full width is 2z√(p(1−p)/n + z²/(4n²))/(1+z²/n), z=1.96. At n=300 the widths are 11.24, 9.03 and 6.82 percentage points for p=.5, .8 and .9. At .8 the respective English, mixed and Hindi widths are 12.73, 16.37 and 19.95 points.

For paired outcomes let D be +1 or −1 for discordance, zero otherwise. With discordance q and mean difference δ, Var(D)=q−δ². Near equality use half-width 1.96√(q/n). For 80% power against a provisional −.02 lower margin at true equality, one-sided α=.025, use ceiling(q × ((1.96+.84162)/.02)²) independent pairs.

| Hypothetical q | Half-width at 300 | Independent pairs for ±2 points | Approximate pairs for 80% power |
|---:|---:|---:|---:|
| 5% | 2.53 pp | 481 | 982 |
| 10% | 3.58 pp | 961 | 1963 |
| 20% | 5.06 pp | 1921 | 3925 |
| 30% | 6.20 pp | 2882 | 5887 |

These approximations ignore clustering, low discordant counts and training-seed variability. Only 20 test paths exist, with 15 related variants per path and a single opening pattern. For equal cluster sizes a sensitivity design effect is 1+14ρ for within-path correlation ρ. At ρ=.1 the nominal 300 becomes roughly 125 independent observations. Use validation discordance and cluster simulation before lock. Expand independent paths, use cluster-paired uncertainty and require both task and exact-argument lower bounds above the separately approved margin plus safety checks. The argument endpoint has different eligible counts. This test supports exploratory comparisons only. The two-point margin remains unapproved.

## Outstanding limitations

Common rendering and policy code can share errors with replay. The challenge set lacks blinded external authors. No linguistic review or external validity is claimed. Human review, independent coverage, stricter ASR realism and broader policy cases remain open. Preserve the approved split boundary, do not tune on holdouts and stop before Phase 3.
