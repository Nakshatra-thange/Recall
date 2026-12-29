# RECEPT synthetic receptionist conversations v2.0

**Engineering candidate. Human review pending.** This dataset contains no customer transcripts. It uses deterministic scripts and simulated tools without external generation, voice recordings or paid APIs. Use for constrained dialogue research only. No model was trained or scored against the holdouts.

| Split | Conversations | English | Mixed bucket | Hindi | Messages | Assistant decisions |
|---|---:|---:|---:|---:|---:|---:|
| Train | 2400 | 1200 | 720 | 480 | 32640 | 15120 |
| Validation | 300 | 150 | 90 | 60 | 3930 | 1815 |
| Test | 300 | 150 | 90 | 60 | 3930 | 1815 |
| Challenge | 150 | 75 | 45 | 30 | 2610 | 1230 |

Mixed is a collection stratum that includes Roman Hindi. Main has 700 code-switch and 200 Roman Hindi variants, challenge has 35 and 10. These are authored rendering modes. Naturalness, actual switch frequency and dialect coverage await review. Do not label all 900 mixed examples as independently verified Hinglish.

## Coverage and imbalance

Each main family has 150 episodes. Ten information-order paths include direct, missing time, missing service, catalog inquiry, multiple missing fields, either of two days, relative time, reversed information order, unsupported service and missing day. English and Hindi phrases include spoken hours, named callers, corrections and informal requests. A lack of live clinic context, accents, actual ASR and independent authors limits transfer.

| Families | Distinguishing behaviors |
|---|---|
| standard, reschedule, cancel, withdraw | Commit, move, remove or preserve an existing booking |
| correction, multiple, after_booking | Change after a check, revise twice or move after a successful write |
| unavailable, recovery | Reject occupied slot, check alternatives and optionally revise |
| timeout, validation, conflict, lost_reply | Retry reads, handle invalid writes, lose an offered slot or reconcile a committed timeout |
| duplicate, unknown | Same-key replay or unavailable reference |
| unsupported_confirmation, adversarial | Decline false proof or bypass instruction |
| decline, outside, escalation | Respect refusal, redirect irrelevant questions or queue human contact |

The [ten challenge programs](../src/recept/datasets/challenge.py) each generate fifteen variants. They combine ASR-style ambiguity, multiple corrections, conflicting preferences, post-commit changes, retries, refusal and escalation. Separate hand-authored paths share language fragments, tokenizer and backend with the main set. No blinded independent author was available. Do not tune on these cases. The stress set is separate but cannot establish independent external validity.

Difficulty is hard for injected faults, at least two state revisions or four calls. Otherwise medium requires a revision, at least three user messages or three calls. All others are easy. The 3000 main episodes comprise 210 easy, 1590 medium and 1200 hard. Revision counts include invalidating a tentative visit when switching to cancellation.

## Leakage and governance

Allocate whole 15-member paths before realization. All eight training openings are disjoint from validation's two-day ambiguity and test's missing-day opening. End goals and some utterance fragments recur deliberately. This makes the comparison a narrow test of compositional transfer with opening style confounded by split. The 300 test rows cover only 20 path groups. They cannot be treated as 300 independent tasks.

Exact and normalized transcripts exclude the common system message. Normalize NFC, lowercase by casefold and collapse whitespace. Replace fictional names, services, references, dates and numerical expressions in spoken text. Compare complete delexicalized transcripts, event sequences and character 5-gram sets using an exact global-frequency prefix join and Jaccard threshold 0.8. Caller turns in test and challenge are also screened against Phase 1 normalized user turns and entity-masked word sets. Common domain wording is unavoidable. Lexical checks cannot exclude semantic paraphrases. The 3150 rows have 3061 unique delexicalized strings. Repetition within groups is a limitation.

Keep test and challenge locally restricted to structural checks until final lock. The files are separate, not cryptographically sealed. Use only processed/train.jsonl for eventual training. The [manifest](../data/manifests/v2.json) fingerprints all split and review files. New edits require a fresh manifest and complete audit. Publication, final language approval and formal statistical claims are outside this release.

## Amendment 01 release 2.1

The preceding v2 results remain historical. [2.1 manifest](../data_v2_1/manifest.json) covers 2,400 training, 300 validation, 300 test and 150 separate challenge conversations. Three renderings share each problem. Only 20 continuation parents underlie the test split. All content is synthetic. Human quality approval remains outstanding. Do not pool releases or train on held-out records. See the [comparison](../reports/phase2_amendment01/REPORT.md).
