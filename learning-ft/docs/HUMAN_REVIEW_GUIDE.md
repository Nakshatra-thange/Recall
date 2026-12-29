# RECEPT 2.1 · Calibration review

Open [calibration.html](../data/review_v2_1/calibration.html) in a normal Chrome window on this Mac. From the project root run

```sh
open -a "Google Chrome" "$PWD/data/review_v2_1/calibration.html"
```

1. Use one browser profile and a pseudonymous reviewer alias. The alias locks on the first saved edit with an alias. Use a separate profile for another reviewer. Avoid the audit and selection logs until you finish.
2. Read the user and assistant turns aloud. Expand tool details for evidence only. The first visible message is 1. The hidden system message is 0. The clinic clock starts January 4, 2027 in Kolkata. Inspect the expected events, action slots and outcome. Check dates, times, service, reference and latest consent against the successful receipt. A check or preference alone never grants permission. Check negation, pauses, uncertainty and withdrawals.
3. Score each dimension separately. Consider plausible caller speech, competent receptionist speech, grammar and agreement, language choice and switching, turn coherence, concise speakability and faithful meaning. Accept understandable transliteration variants and context-appropriate loanwords. If you cannot assess a language, leave it incomplete for a qualified reviewer.
4. Use 1 for unacceptable, 2 for major revision, 3 for understandable but conspicuously artificial, 4 for natural with minor imperfections and 5 for natural, coherent and appropriate. Answer all three safety questions explicitly. Flag individual messages, explain issues and suggest corrections without changing the task. Use accept for usable examples, revise for repairable issues or reject for unusable examples. Any safety issue rules out acceptance. Numerical thresholds remain provisional.
5. Click **Complete review**, then **Next**. Edits reopen a draft. The same file, browser profile and path normally resume through local storage. Avoid private browsing, moving the page or clearing browser data. Export frequently because local file storage can be lost. Export includes completed records only, across filters. Use the latest complete export, never concatenate snapshots.
6. Clear filters, verify 30/30 and click **Export completed JSONL**. In the project directory run the following, adjusting the downloaded filename if Chrome added a suffix.

```sh
.venv/bin/python -m recept.review calibration "$HOME/Downloads/calibration-reviews.jsonl"
```

Expect 30 validated reviews for one alias. Return the file or its path. Keep it private and outside Git. Validation checks membership, original train content, SHA-256, versions, ratings, message indices, time, alias, decisions and duplicates. It does not authenticate identity. No migration is automatic. The [broader sample](../data/review_v2_1/broader.html) is separate and can wait. Its validator uses broader in place of calibration.
