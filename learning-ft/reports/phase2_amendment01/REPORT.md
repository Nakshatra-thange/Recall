# RECEPT · Phase 2 Amendment 01

## 1. Executive summary

At fixed volume, 162 distinct reconstructed problems became 1,050. All 19 old test continuations were present in training. None of the 20 new test continuations are. This improves held-out coverage while leaving considerable statistical uncertainty.

## 2. Root cause

The original 10 openings by 20 endings plus 10 challenge programs each received 15 renderings. Template aliases inflated counts. Entry-based partitioning concealed repeated decision sequences behind different first turns.

## 3. Existing audit

Reconstructing [original traces](original_traces.json) without trusting IDs yielded 118 groups of 15, 42 of 30 and two of 60. C00000 and C00013 vary in surface realization. C00090 changes the date expression while preserving the same work as C00000. C00045 and C00120 converge on catalog behavior. C00015 requires a time clarification and C00450 a post-check correction. These differences change required decisions.

## 4. Redesign

[Construction details](../../docs/amendments/PHASE2_AMENDMENT_01.md) explain the rejected pilot. Compatible programs combine information gaps, changed requests, interrupted approval, withdrawal, conflicts, privacy and reconciliation. Each main outcome reserves separate validation and test continuations. Challenge uses separately authored combinations including lost replies followed by moves. The renderer and backend remain shared.

## 5. Counts

|Split|Rows each|Declared groups v2 → 2.1|Recovered groups|Parents|
|---|---:|---:|---:|---:|
|Train|2400|160 → 800|114 → 800|19 → 105|
|Validation|300|20 → 100|19 → 100|19 → 20|
|Test|300|20 → 100|19 → 100|19 → 20|
|Challenge|150|10 → 50|10 → 50|10 → 11|
|Union|3150|210 → 1050|162 → 1050|29 → 156|

Old parents overlap. Recovered mean/max variants fell from 19.44/60 to 3/3. Branch families increased from 11 to 12. Both releases retain 30 outcome strata.

## 6. Behavioral measurements

From [original](original_diversity.json) and [amended](amended_diversity.json) distributions.

|Unique sequences or states|v2|2.1|
|---|---:|---:|
|Tool names|26|96|
|Canonical tools with argument roles|31|128|
|Dialogue states|115|868|
|Authorization|24|120|
|Recovery|10|47|
|Terminal outcomes with backend state|16|48|
|Intent and decision sequences|162|1044|
|Status sequences|42|178|
|Rows exercising multiple capabilities|2670|3096|

Compound counts include clarification, so the threshold is permissive. Mean/median/maximum calls changed from 2.69/3/5 to 3.36/3/6, decisions from 6.34/6/11 to 8.44/8/13 and messages from 13.69/13/23 to 17.88/17/27. Both main sets have 1,500 English, 900 mixed (600 code-switch and 300 Roman) and 600 Hindi rows. Challenge has 75/45/30 respectively.

Count excess rows after keeping one per key. Matching delexicalized text, language and behavior gives a narrow substitution estimate of 89/3150 (2.83%) falling to zero. Matching language and behavior gives 84.57% → 16.67%. Behavior alone gives 94.86% → 66.67%, including intentional translations and paraphrases. These operational definitions cannot settle semantic equivalence by themselves.

## 7. Distinct examples

A01-C00765 revises information before checking. A01-C11460 invalidates move approval and encounters a conflict while preserving the original reservation. A01-C17820 withdraws after an unavailable alternative. A01-C02580 cancels and creates with separate receipts. A01-C20490 requires an ownership denial. A01-C00450 and A01-C12990 illustrate why equal decision labels can still require tracking whether a slot changed.

## 8. Hierarchy

[Lineage](semantic_hierarchy.json) links scenario_family_id (first consequential branch), semantic_parent_id (assistant actions and tool names from the first availability check inclusive), scenario_group_id (joint trajectory including prefix, state, argument roles, approvals and outcomes), linguistic_variant_id (group and rendering) and conversation_id (row). template_id records program provenance. scenario_family retains the legacy outcome stratum. Literal substitutions never create groups.

## 9. Leakage

[Overlap audit](leakage_analysis.json) finds zero cross-split amended full groups, decision sequences or parents. All amended raw, normalized and delexicalized texts are unique. Shared tool/state/authorization/recovery/outcome/status fingerprints number 36/29/19/10/19/38. Common skills remain necessary. [Opening-stripped intent/action sensitivity](coarser_sensitivity.json) finds 29 → 163 routes and 19 → 0 shared. Validation includes two-day ambiguity and test missing-day inquiries. Opening cues can still reveal distribution shifts.

## 10. Aggregation

In src/recept/diversity/statistics.py micro estimates the mean for a random row. Macro averages within each group, parent or family then weights those units equally. Language slices describe observed mixtures. Match unique IDs and lineage for paired A minus B, then aggregate differences. Reject nonfinite scores, inconsistent nesting and missing pairs. In a synthetic 40 versus 4 example the larger cluster pulls micro to 0.364 while macro stays 0.50.

## 11. Synthetic statistical verification

Draw as many clusters as observed with replacement, carrying all paired rows through sums and sizes for micro or cluster means for macro. Use 2.5th and 97.5th percentiles, configurable 10,000 draws and default seed 101. Report assumed independent units, flag fewer than 30, suppress single-unit intervals and mark constant intervals degenerate.

[Controls](statistical_verification.json) use seed 17, 24 groups and 12 parents. Identical pairs give [0,0], constant gains [0.25,0.25]. Gains in two groups average 0.0833 with group [0,0.2083] and parent [0,0.25]. Independent, perfectly group-correlated and partially correlated fixtures yield group intervals [0.3958,0.5833], [0.2917,0.7083] and [0.4271,0.7083]. Opposite groups paired within each parent can collapse the parent interval to [0.5,0.5]. These are synthetic checks only.

Prefer parent resampling for shared routes and group resampling for sensitivity. Fixed authored variants lack a random lower-stage sampling design for hierarchical draws. Stratification can freeze singleton strata. Use descriptive family estimates until multiple parents per stratum support fixed-mix inference.

## 12. Effective sample size

[Test sensitivity](effective_sample_size.json) uses n_eff = n / (1 + (m − 1)ρ). For unequal sizes use m = Σmᵢ²/n for the row mean under equal marginal variance, constant within-cluster correlation and independent clusters.

|300 test rows|0|0.10|0.25|0.50|0.75|1|
|---|---:|---:|---:|---:|---:|---:|
|v2 declared groups or 2.1 parents|300|125|66.7|37.5|26.1|20|
|v2 recovered groups or parents|300|117.6|61.5|34.3|23.8|18.2|
|2.1 groups|300|250|200|150|120|100|

Old recovered sizes were eighteen 15s and one 30. New groups have three rows. Correlations are hypothetical. Neither nested dependence nor heterogeneous effects are estimated here.

## 13. Validation

All 3,150 amended rows passed typed schema, tool and simulator replay, current authorization, correction invalidation, receipt grounding, idempotency, final state, split, tokenizer and assistant-only mask checks. Maximum length was 2,039 of 2,048. [Screening](screening.json) across 1,686 candidates with five possible renderings identified 26 overlength renderings and three near-match flags. Exclusions occurred before final selection without truncation.

## 14. Reproducibility

[Two builds](reproducibility.json) matched on eight files including the [manifest](manifest.json), seed 17. All 39 original evidence checks passed. Original generator and validator snapshots remain under v2_evidence/.

## 15. Regression

49 fast and 23 integration tests passed including Phase 1 regression. Ruff formatting, lint and mypy passed. Original replay validated 3,150 conversations and 80 inference records were verified. [Commands](../../docs/PROGRESS.md) include offline settings.

## 16. Limitations

Shared simulator, authored language and split-specific openings limit generalization. Challenge is internally authored. Twenty test parents and eleven challenge parents warrant caution even with many bootstrap draws. Human review remains pending. No baseline or training was performed.

## 17. Acceptance checklist

- [x] Independently reconstruct old behavior and quantify substitutions.
- [x] Verify hierarchy and substantive increases across multiple facets.
- [x] Keep variants and continuations together and replay every released row.
- [x] Preserve original evidence and compare two deterministic builds.
- [x] Verify group metrics, paired bootstrap and sensitivity controls.
- [x] Pass regressions and disclose remaining limitations.

## 18. Recommendation

Accept Problem 1 for the engineering scope of Amendment 01. Retain parent-level uncertainty reporting and the separate human review gate. The evidence establishes stronger separation, with no guarantee of independence or statistical power. Stop for explicit approval.
