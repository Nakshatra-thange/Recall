# Reproduce the corpus

From learning-ft, use the locked environment and the original local tokenizer cache. See the [inference guide](INFERENCE_GUIDE.md) for clean-machine setup. Generating data requires no model weights or API. The existing pinned tokenizer files must be present. The simulator has no external effects.

```sh
export UV_CACHE_DIR=.cache/uv HF_HUB_OFFLINE=1
uv sync --locked --offline
uv run python scripts/split_dataset.py
uv run python scripts/generate_dataset.py
uv run python scripts/validate_dataset.py
uv run recept data audit
uv run python scripts/inspect_dataset.py
uv run python scripts/inspect_loss_mask.py
uv run python scripts/reproduce_dataset.py
```

Use a fresh checkout for a replacement generation. Generation rewrites data outputs and Phase 2 summary JSON. On an existing candidate prefer reproduce_dataset.py, which generates a second tree in temporary storage, compares every data hash, manifest bytes and six summary files, writes the reproducibility report and replays the original splits. Keep reviewer edits outside the generated data directory. Retain failures and the original version before revising a generator. The split script displays assignments, the generator materializes them after validation.

- data/schemas and data/scenarios hold the schema and assigned paths. data/raw stores candidates. data/validated and data/splits contain accepted records. data/rejected records group, variant and failure reason. Generation exits with an error on rejection or leakage.
- data/processed/train.jsonl holds arrays in train-split order without hidden annotations. data/manifests/v2.json stores SHA-256 hashes and the exact seed and tokenizer commit. Raw and processed data are Git-ignored. Reports contain small examples from training only.
- The original short CLI prompt cap is unrelated to dataset length. Materialize whole conversations at 2048 or use dynamic padding by length under that cap. Never slice a dialogue to fit a limit. If a future record overflows, quarantine, redesign its entire lineage and revalidate.

## Review procedure

Copy [the CSV](../data/review/sample.csv) outside the hashed tree. The panel samples 150 training records across all 20 families with 60 English, 60 mixed and 30 Hindi. It contains 11 easy, 76 medium and 63 hard cases. Include successful and unsuccessful outcomes. This panel is for triage. The original broader review requirement still applies before quality approval.

Two bilingual reviewers should score each dimension 0 for unacceptable, 1 for revision or 2 for acceptable. Use NA for inapplicable features. Preserve independent sheets and adjudicate disagreements. Record ID, reviewer, date, decision and specific offending turn in notes.

| Dimension | Check |
|---|---|
| Naturalness | Idiomatic word order, script, respectful register and credible code switches |
| Facts | Dates, local times, services and reference numbers agree with observations |
| Tools | Correct type, arguments, permission, retry key and operation |
| Coherence | No stale preferences, missing conversational links or inconsistent speaker |
| Clarification | Ask only for missing or genuinely ambiguous details |
| Corrections | Replace stale values, recheck dependent slots and renew approval |
| Voice | Short, speakable sentences without reading JSON aloud |
| Grounding | Every success matches a current authorized receipt |

Any unsupported confirmation, unauthorized operation or incorrect receipt blocks acceptance. Quarantine affected groups, record changes, rerun leakage and hashes and repeat review. No annotations are supplied by this project.
