# RECEPT · Amendment 02A

## 1. Executive summary

Engineering preparation passed. Screening covered 3,150 approved v2.1 conversations and 32,397 natural-language turns. The clearest voice issue was a machine-formatted timestamp in 558 assistant questions. No human judgments were collected. Read the [review guide](../../docs/HUMAN_REVIEW_GUIDE.md) before looking at examples if serving as a reviewer.

## 2. Findings

[Automated audit](linguistic_audit.json) and [role and subgroup statistics](language_statistics.json) separate counts by rendering mode, outcome family, branch family, semantic parent and event. [Turn-level observations](flagged_examples.jsonl) are local research evidence. All 3,150 conversations include a template occurring at least 100 times within a mode and role. Shared safety phrasing can be appropriate. The high coverage makes this a poor standalone triage criterion.

## 3. English

Contractions occur naturally in caller introductions and assistant closings. Generic service labels produce awkward wording such as “about dental” and “Booked skin”. “Please specify one date and exact time” has a written register. “Which day and time suit you?” may be an efficient single clarification despite the compound-question flag. Receipt terminology can sound internal. Check whether alternatives keep refusal and uncertainty explicit.

## 4. Hindi

Service nouns can stack postpositions in phrases such as “त्वचा की जाँच की बुकिंग”. Time and date sequences can sound compressed without को. Review whether the service needs a different verb agreement, whether polite बताइए fits the interaction and whether gendered self-reference stays consistent. Everyday बुकिंग can be appropriate. A raw timestamp interrupts Hindi word order. These linguistic assessments are hypotheses for fluent review.

## 5. Roman Hindi and Hinglish

Code-switch caller turns include 1,838 switch candidates, 638 Roman candidates, 40 mixed-script turns and 728 English or undetermined turns. No separate English-with-Hindi-marker hits under the narrow pronoun rule. Roman Hindi callers have 1,432 Roman candidates and 200 undetermined or English turns. “works for me” can be a plausible short switch. “ke liye shifted hai” warrants a check of verb placement. Compare caller informality with assistant politeness in context. English borrowings alone do not establish a language mismatch.

## 6. Voice

16,401 spoken assistant turns averaged 9.38 words, 47.36 characters and 21.02 standalone tokens. The respective medians were 9, 49 and 19, p95 values 16, 71 and 54, maxima 16, 79 and 67. There were 1,469 responses over 15 words. No unresolved placeholder or raw JSON brace hits. Check abbreviations, lists, references, simultaneous questions and repeated details aloud. A receipt readback may be essential. No TTS or latency measurement was performed.

## 7. Semantic consistency

No detected event, value, result, approval or receipt mismatches under the [specified checks](../../docs/amendments/PHASE2_AMENDMENT_02A.md). Confirmations aligned with receipt-bearing results. A pause after approval, a declined cancellation and a withdrawal all demand different interpretations. “Haan, par bhejne se pehle rukiye” includes both assent and a wait condition. “No reply yet” cannot establish failure. Intent, scope of negation and implied commitments remain human questions. A shared template error could pass every structural check.

## 8. Diversity

Exact and normalized unique counts coincided. Patterns use the underlying template without the greeting. D1 and D2 are unique normalized unigrams and within-turn bigrams divided by their respective totals.

|Mode and role|Turns|Unique|Patterns|D1|D2|Mean words|Mean chars|Mean tokens|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|English caller|7940|2283|50|.014|.033|7.88|40.30|11.49|
|English assistant|8139|2462|29|.013|.033|9.51|49.35|14.35|
|Hindi caller|3180|977|41|.020|.048|7.80|36.74|34.93|
|Hindi assistant|3263|1023|28|.018|.031|9.91|45.39|43.54|
|Roman caller|1632|564|41|.028|.065|7.13|38.00|15.65|
|Roman assistant|1673|606|28|.021|.047|8.74|46.61|18.94|
|Switch caller|3244|1006|41|.023|.058|6.66|34.62|12.14|
|Switch assistant|3326|1065|28|.017|.036|8.86|44.82|16.30|

Overall 4,830 unique caller strings collapse to 173 patterns and 5,156 assistant strings to 113. Excess exact occurrences total 11,166 and 11,245 respectively. There are 24 assistant clarification and 25 caller correction patterns. The top assistant opening asks for service, date and time 457 times. The callback queue statement closes 307 conversations. “i found” occurs 1,536 times. The statistics include top patterns and n-grams through order three. Corpus size, morphology, script, name insertion and tokenizer segmentation confound language comparisons.

## 9. Severity

[Taxonomy](defect_taxonomy.json). Engineering classification assigns MAJOR to 558 literal ISO insertions in 558 conversations across 186 groups (282 English, 106 Hindi, 58 Roman and 112 code-switch). The observed format is certain. Its severity is provisional. Zero CRITICAL or MINOR cases independently established. OBSERVATION covers all 3,150 conversations because reuse is ubiquitous. Counts overlap. Human defect rates and severity counts are unknown.

## 10. Training examples

- A01-C00930, message 12. After creation and a cancellation request the assistant asks “Cancel B82047 for skin on 2027-01-05T11:00?” The user declines. The original booking must remain.
- A01-C00000, message 1. “I'd like to see someone at 3 pm on January 24 about dental.” A service code becomes a noun.
- A01-C01768, message 14. “B10809 अब 21 जनवरी शाम 4 बजे दाँतों की जाँच के लिए है।” Check the spoken date transition.
- A01-C01781, message 16. “B33756 ab 9 January subah 9 baje par physio ke liye hai.” Review the postposition after baje.
- A01-C01763, message 14. “B11214 ab 21 Jan 4 pm par dental checkup ke liye shifted hai.” Check the switched predicate.

## 11. Root causes

Shared event-to-text columns, limited parity-based alternatives, literal service labels and direct interpolation of old_at explain the observed patterns. Variant-specific introductions and reference numbers inflate surface uniqueness. A date formatting change should be localized to realization and preserve the original visit.

## 12. Sampling

Seed 202 shuffles training rows. Each calibration language bucket receives three random, four targeted and three coverage-driven selections. Targeting uses voice, grammar, switching, alignment, technical or length flags. Greedy inverse-frequency weighting favors unseen parents, then balances outcome families, difficulty, length bins, call counts, outcomes, script and branches. [Selection log](selection.json) stays outside the interface. Calibration spans 30 parents. The additional 150 include 50 per bucket and cover 105 parents. Both span 20 outcome families, 12 branches, three difficulties, five length bins, six tool counts, ten outcomes and four modes. All 180 groups are distinct. Neither sample supports an unbiased prevalence estimate.

## 13. Interface

Open [calibration](../../data/review_v2_1/calibration.html) locally in Chrome. Use the same profile to resume. Expand calls, inspect expectations, flag messages and score the seven dimensions. Export completed records only. The [schema](../../data/review_v2_1/annotation_schema.json) is supplemented by the Python validator for cross-field and hash checks.

## 14. Proposed work

[Prioritized plan](remediation_plan.md) and [impact index](impact.json) cover evidence, affected groups, template counts, regression risks and possible changes. First adjudicate safety, then cancellation formatting and context, then language-specific phrasing and repetition. No generation changes made.

## 15. Tests

56 fast and 24 integration tests passed. Formatting, Ruff and mypy passed for 48 files. Two runs matched all nine screening and sample hashes. Both preservation inventories passed. Isolated Chrome exercised blocked acceptance, draft restoration, message flags and JSONL export. One synthetic record passed import. Negative tests cover malformed ratings, versions, alias, decision, IDs, hash, message range, duplicates and sample boundaries.

## 16. Limitations

Template checks cannot independently judge meaning. Thresholds are provisional. Spoken timing, dialect preference, grammar and politeness need humans. No model judgments, training or baseline. Browser storage is local and can be cleared. Directory symlinks must be preserved.

## 17. Preparation checklist

- [x] Verify v2.1 and preserve existing evidence and parent repository.
- [x] Screen every conversation and report language, family, parent and role.
- [x] Document actual formatting defects and possible semantic risks.
- [x] Verify both training-only collections and repeated hashes.
- [x] Test interface export, validation and regression.
- [x] Prepare remediation proposals without changing the corpus.

## 18. Human handoff

Follow the [guide](../../docs/HUMAN_REVIEW_GUIDE.md), complete all 30 calibration cases, export, validate and return the JSONL. Human approval is pending. Stop here.
