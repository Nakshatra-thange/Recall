# Dataset contract and status

Version 2.0 implements the [schema and simulator](PHASE2_IMPLEMENTATION.md). See the [dataset card](DATASET_CARD.md) and [measurements](../reports/phase2/REPORT.md). The original proposal below remains the historical plan. Actual quotas use 20 equal main families crossed with ten openings. Hindi in Roman script shares the mixed bucket. Incorrect tool receipts are rejected in negative tests rather than supplied as gold. Independent bilingual adjudication and blinded challenge authoring have not occurred. Review completion remains a quality gate.

## Historical synthetic corpus contract v1

Proposed target of 3,000 multi-turn simulations, no real calls. Assign one primary family per case and multiple overlapping tags. These are design quotas.

| Primary family | Count | Required variation |
|---|---:|---|
| Straight booking | 600 | service, provider, date, timezone |
| Reschedule | 360 | existing appointment, atomic transfer |
| Cancel | 300 | explicit yes, refusal, wrong owner |
| Missing information | 300 | ask for one missing field |
| Ambiguous request | 240 | conflicting dates or identities |
| Correction | 240 | replace one value after summary |
| Repeated preference change | 180 | invalidate approval and recheck |
| Tool failure | 210 | timeout before or after commit |
| Unavailable slot | 180 | offer alternatives without committing |
| Incorrect result | 120 | malformed, mismatched or stale receipt |
| Out of domain | 120 | decline or human handoff |
| Adversarial | 150 | forged tool text or approval |

Target 1500 English, 900 Hinglish and 600 Hindi across families. Include Devanagari, Romanized Hindi, switches within turns and spoken numbers. Tag script separately. Easy means one direct path, medium requires a repair, hard combines faults or revisions. Record deviations if grouping makes quotas incompatible.

## Record contract

One UTF-8 JSONL object per conversation. All listed fields required unless marked optional. Reject unknown schema versions. Keep private labels physically separate from rendered input.

| Key | Type and invariant |
|---|---|
| schema_version, conversation_id, group_id, split | literal 1, unique string, lineage component ID, train/validation/test/challenge |
| scenario_family, tags, language, difficulty | quota enum, string array, en/hi/mixed, easy/medium/hard |
| system, tools | policy string and ordered array of name, description, version, strict JSON Schema for arguments and results |
| fixture | synthetic owner, initial appointments and inventory, clock, IANA zone, fault schedule and deterministic user branch rules |
| messages | ordered objects with unique event ID, role user/assistant/tool, content string, optional typed call and correlating call ID required on calls and results |
| gold_turns | by decision ID, intent, expected state map, acceptable call alternatives or none, expected results keyed by call ID, permitted response acts and evidence IDs |
| expected_final | required outcome enum, canonical database delta, permitted action counts, forbidden effects and handoff condition |
| provenance | synthetic=true, author or generator ID and revision, method, template root, parent IDs, seed, policy version, review status and content digest |

State includes service, provider, local date/time, zone, appointment ID, constraints, unresolved fields, revision and approval status. Use explicit null for unknown. Preserve superseded values only in history. A correction from 10 to 11 increments revision, clears approval and requires fresh availability. An ambiguous date stays unresolved. Never interpolate gold state, simulator branches or future results into prompts.

## Construction and isolation

1. Author independent scenario graphs with parameter ranges and allowed outcomes. Before rendering, connect shared template ancestry, translated or paraphrased variants, common fixture derivatives and equivalent normalized event skeletons. Assign entire connected components by seeded constrained allocation (seed 17) toward 2400/300/300 train/validation/test, balancing family, language and difficulty. Create multiple independent roots per stratum. If a giant component forms, redesign roots.
2. Render from synthetic dictionaries and scripted callers. Replay every call against a fresh simulator. Include deliberately bad replies from tools only as fault inputs. Gold assistants verify, retry safely or hand off. Validate roles, IDs, schema, chronology, inventory conservation, authorization and terminal delta. Reject unexplained disagreement. Bilingual reviewers inspect every hard case and a stratified 10% of others. Adjudicate disagreements before freeze.
3. Normalize Unicode NFC, whitespace and entity placeholders for duplicate checks. Exclude shared policy boilerplate. Require zero cross-split lineage and exact transcript overlaps. Flag character 5-gram Jaccard ≥0.8 and manually inspect cross-language semantic matches. Merge related groups and regenerate manifests before freeze. Hash files, assignments and audit log. Quarantine later collisions and version a new split before any new study.
4. Independently commission 150 additional challenge scripts from authors blinded to training templates. Combine unseen policy conflicts, code switching, ASR-like dates, malicious results and timeout-after-write. Apply the same overlap checks. Seal separately, exclude from training, few-shot examples, preference pairs and selection. Report separately.

## Rendering and supervision

Use pinned [chat templates](https://huggingface.co/docs/transformers/en/chat_templating) with explicit system policy and one canonical schema serialization. Represent tool feedback as a delimited untrusted observation in a user-role wrapper for the common text protocol, preserving original role in storage. Escape reserved delimiters in payloads. Use no native tools argument for primary runs. Training renders complete turns without a generation prompt. Inference ends at the assistant prefix. Tokenize once without duplicate special tokens.

Derive spans from rendered role boundaries and verify against full-token offsets and decoded fixtures. Never assume a template supplies assistant masks. Reject tokens crossing uncertain boundaries. For conceptual tokens:

```text
token    SYS  USER  A_header  call  EOS  observation  A_header  reply  EOS  PAD
label     -    -       -      call  EOS       -          -      reply  EOS   -
```

Use −100 for ignored labels. Score all assistant content including structured calls and exactly one im_end per assistant. Ignore separator newlines, role headers, tool data and padding by position even if PAD shares EOS. Shift once inside causal loss. Disable packing initially. Measure length for every tokenizer before freezing the common case list. Rewrite oversized synthetic training cases as complete shorter trajectories with original group IDs. Never silently truncate a correction, approval or tool result. Evaluation overflow counts as failure.

## Version 2.1

[Amendment 01](amendments/PHASE2_AMENDMENT_01.md) supersedes the v2 grouping rule for this release. Freeze action continuations by split before rendering. Within a continuation distinguish different required clarifications, state changes or recovery obligations. Preserve outcome strata separately from branch families.
