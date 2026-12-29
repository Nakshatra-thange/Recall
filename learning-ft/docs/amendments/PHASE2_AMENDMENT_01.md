# Phase 2 Amendment 01 · Semantic diversity and statistical dependence

The [acceptance report](../../reports/phase2_amendment01/REPORT.md) compares frozen v2 against [2.1](../../data_v2_1/manifest.json). Historical Phase 2 measurements refer to v2. Keep releases separate. No baseline, training or new phase is authorized.

## Retrospective and design

High · RESOLVED. The old planner counted combinations of entry template and ending. Fully specified relative and absolute dates can require exactly the same work. A split by entry could expose every test continuation during training. Reconstruct behavior independently from typed conversations in src/recept/diversity/trace.py. Canonical JSON hashes omit prose, language, identity, literal dates and template keys. Preserve slot equality by first occurrence and reference roles by provenance. Compare ordered intents and decisions, tools, results, revisions, known fields, availability, approvals, exceptional results and recovery, terminal action, handoff, receipts and remaining ownership. A changed surface alone never qualifies.

Medium · RESOLVED. An early planner separated full traces yet all 100 test intent/action continuations appeared in training after removing openings. See pilot/ in the report directory. Freeze whole action continuations first, dropping even intent labels for this boundary. Keep initial clarification differences at the finer group level. A parent can merge substantively different corrections. This conservative choice reduces available resampling units.

Medium · RESOLVED. Pilot checks exposed stale unsupported intents on resumption, a missing move-conflict fixture and a 2,061-token stress case. Restore availability intent, trigger the intended conflict and remove a redundant authored correction before freezing the challenge plan. Screen complete candidates against the existing cap and near-match rules. Exclude affected programs before selection. Never clip outputs.

Medium · ACCEPTED LIMITATION. Authored policies share components and correlate entry conditions with splits. Low · DEFERRED to Phase 2 human review. Establish naturalness and semantic judgments on 2.1 separately. Existing review materials concern v2 only.

## Construction and reproduction

programs.py curates compatible continuations by outcome, reserves distinct validation and test routes, then interleaves eligible training paths and selects information prefixes. stress.py independently specifies ten stress paths with five openings apiece. Both use the same simulator and language renderer. Freeze programs before producing release variants. Keep the original wire schema 2.0 with typed lineage extensions for dataset 2.1. Validate lineage before replaying the base projection.

From the project root with the locked environment, cached tokenizer and original validated corpus present, run the following. The first command uses the retained candidate screen. Add --verify-screen to recompute it.

```sh
export HF_HUB_OFFLINE=1 UV_CACHE_DIR=.cache/uv
uv run --offline python scripts/amendment01.py
uv run --offline python scripts/audit_amendment01.py
shasum -a 256 -c reports/phase2_amendment01/v2_evidence/original.sha256
```

Two isolated builds must agree before publication. An existing release must match. Recheck serialized traces and both manifests independently. Keep data_v2_1 local and excluded from Git.
