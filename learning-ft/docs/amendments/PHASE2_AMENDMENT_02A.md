# Amendment 02A · Linguistic screening and calibration preparation

[Findings](../../reports/phase2_amendment02a/REPORT.md) · [Reviewer guide](../HUMAN_REVIEW_GUIDE.md)

## Evidence and boundaries

The approved v2.1 release is read only. The eight release digests match Amendment 01. The 39-entry preflight inventory covers release files, prior amendment evidence and existing tests. Separately check the 39 original evidence digests. Byte identity covers the hierarchy, split membership, events, simulator outcomes, tool calls, authorization and processed labels including ignored positions. No additional claim about the correctness of those unchanged labels follows from hashing.

Generator audit used datasets/generate.py, datasets/language.py, diversity/words.py and the serialized event, state and tool traces. Plans freeze group and parent before rendering. Seed 17 and program index select common service, January day and hours. Variant selects intro, name, script and reference allocation. The renderer splits a hand-authored four-column string by language mode, with limited alternate templates selected by parity of variant plus event length. No translation model is involved. Corrections advance the slot and invalidate stale consent. Simulator receipts select successful response acts. Retry language shares the call envelope. The current cancellation question inserts old_at directly. Text can usually change independently provided the same event, referent, tense, negation, consent and evidence survive.

## Signal interpretation

- High confidence for text identity, counts, literal ISO format, visible scripts and captured template structure. Exact counts include introductions. Normalization case-folds and collapses punctuation and spaces while retaining Devanagari marks. Pattern counts use the event template with placeholders, stripping introductory material, including challenge context. This deliberately understates surface diversity. Frequent means at least 100 occurrences per mode and speaker.
- Medium confidence for template suffix, expected date, time, service, reference, old slot, relative date, approval, tool status and receipt checks. User turns are aligned by excluding response and operation events. Assistant text uses act or retry event. Slot inclusion uses the next assistant state for a caller and the current packet for the assistant, with inventory fallback. A shared source template can be wrong in every rendering. Substring checks can miss an extra value, prefix error or contradictory context. Approval checks cover yes, hold, hold_move, revoke, revise and no. Negation and uncertainty still need bilingual reading.
- High confidence in observed lengths, punctuation strings, placeholders, lists, abbreviations, technical tokens and question markers, low confidence in harm. Spoken assistant text excludes empty tool calls, system text and results. Count whitespace words, Unicode code points and standalone pinned tokenizer tokens without special tokens. More than 15 words is a screening threshold only. Multiple questions include conjunctions before a question mark. Punctuation includes deliberate ellipses.
- Low confidence in grammar, register, apology, formal or informal cues, literal translation, uncertain phrasing and switch placement. See the regular expressions in linguistic_audit.json. Script checks exclude common reference and time markers. English and Hindi word lists distinguish possible switches from Roman Hindi and English with occasional Hindi markers. Short phrases and loanwords are ambiguous. No ratio, dialect or canonical spelling rule applies.
- Low confidence in conversation fit. Echo means four shared lowercase whitespace items with the latest caller. Abrupt means at most three assistant words. Alignment checks question turns followed by close, refusal, redirect, catalog or held. These rules can miss non-answers and count appropriate refusals. No model judge, audio evaluation or human ratings were used.

## Reproduction

Run from learning-ft in the existing locked environment. The audit checks the frozen v2.1 release before processing. The independent review directory is linked under data to keep the original v2 file inventory intact. The two physical directories must stay together. No old manifest exclusions changed.

```sh
export HF_HUB_OFFLINE=1 UV_CACHE_DIR=.cache/uv
uv run --offline python scripts/audit02a.py
uv run --offline python scripts/review_pages.py
shasum -a 256 -c reports/phase2_amendment02a/repeat.sha256
shasum -a 256 -c reports/phase2_amendment02a/before.sha256
shasum -a 256 -c reports/phase2_amendment01/v2_evidence/original.sha256
```

Raw automated flags include held-out synthetic text. Keep them local, out of training and separate from reviewer files. Only training examples are used for the review workflow. No existing data or forecasts should be treated as human judgments.
