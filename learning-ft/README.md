# RECEPT

**Parameter-Efficient Fine-Tuning of Small Language Models for Real-Time Conversational Agents**

Can a specialized sub-billion-parameter instruction model compete with larger general models on receptionist task completion and reliable tool use while reducing memory and inference cost?

A caller changes Friday to Monday after approving a booking. A fluent reply can still confirm the wrong day. RECEPT will measure whether adaptation changes the proposed action, whether the simulator actually commits the correct appointment, and how long the caller waits to hear a grounded answer.

**Phase 2 · dataset engineering.** The local frozen-model CLI, simulated booking tools, 3000 synthetic conversations and 150 challenge variants are implemented. Human review is pending. No trained adapter, live booking service or voice runtime exists.

Read the [Phase 1 audit](docs/PHASE1_AUDIT.md), [dataset card](docs/DATASET_CARD.md), [generation guide](docs/DATASET_GENERATION_GUIDE.md), [Phase 2 results](reports/phase2/REPORT.md) and [interview guide](docs/PHASE2_INTERVIEW_GUIDE.md).

Start with the [inference guide](docs/INFERENCE_GUIDE.md). Review the [implementation](docs/PHASE1_IMPLEMENTATION.md), [model inspection](docs/MODEL_INSPECTION.md), [measurements](reports/phase1/REPORT.md) and [interview guide](docs/PHASE1_INTERVIEW_GUIDE.md).
The parent RECALL project is separate.

## Study map

1. Read the [evidence and model audit](docs/RESEARCH.md) alongside the [mathematical guide](docs/ML_FOUNDATIONS.md).
2. Inspect the [synthetic corpus plan](docs/DATASET_DESIGN.md), [controlled comparisons](docs/EXPERIMENT_PROTOCOL.md) and [scoring rules](docs/EVALUATION.md).
3. Review the [system diagrams](docs/ARCHITECTURE.md), [compute budget](docs/COMPUTE_PLAN.md) and [decision records](docs/DECISIONS.md).
4. Check [phase gates](docs/BUILD_PHASES.md), [status](docs/PROGRESS.md) and [engineering instructions](AGENTS.md) before work.

Planned outputs include versioned synthetic English, Hindi and Hinglish conversations, reproducible prompting and training runs, paired error analyses, memory and latency curves, and a cascaded voice evaluation. Only simulated appointments are in scope. Native speech training, real customer records and production deployment are excluded. A negative comparison is publishable.

## Intended layout

Create each path only when its phase needs it. RECEPT denotes this directory.

```text
RECEPT/
  README.md  AGENTS.md  docs/
  configs/{models,training,experiments}/
  data/{raw,processed,splits}/
  src/recept/{datasets,models,training,evaluation,inference,tools,backend,voice}/
  experiments/  scripts/  tests/  artifacts/  reports/  notebooks/
```

Keep source, small synthetic fixtures and manifests in Git. Keep weights, datasets, checkpoints, raw run artifacts and secrets outside Git.
