# RECEPT engineering instructions

This subtree studies model adaptation for simulated receptionist tasks. Keep the parent RECALL implementation, environment and experimental data separate.

- Before editing read this file, [progress](docs/PROGRESS.md), [gates](docs/BUILD_PHASES.md), [decisions](docs/DECISIONS.md) and relevant study documents. Inspect Git changes. State scope, prerequisites, assumptions, risks and measurable exit checks. Work only on the explicitly approved phase. Stop after reporting it. Obtain explicit approval for every next phase and separately for paid resources or API calls.
- Use Python 3.11+, typed boundaries, small modules and minimal locked dependencies. Check official documentation against actual pins, including LangGraph when introduced. Keep providers replaceable, graph transitions bounded and audio outside the graph. Maintain deterministic fakes, offline Pytest and GitHub Actions. Add placeholder-only .env.example and Git exclusions before configuration or artifacts.
- Use synthetic data only. Enforce owner checks, exact current authorization, idempotency and receipt reconciliation in the simulator. No live bookings. Redact logs and traces. Never commit secrets, corpora, weights or checkpoints.
- Freeze groups before generation. Never train, select prompts or tune on test or challenge cases. Follow [protocol](docs/EXPERIMENT_PROTOCOL.md) and [metrics](docs/EVALUATION.md). Archive immutable raw outputs securely, manifests, versions, revisions, seeds, failures and resume state. Label mocks and estimates. Never invent measurements, assume acceleration, substitute simulated successes or weaken gates.
- Run phase tests, formatting, lint and types. For docs alone validate links, diagrams and consistency. Record commands, outcomes, exclusions, blockers and negative results in progress. Update architecture and decisions with alternatives and consequences. Report failures and stop at unmet gates.

## Mandatory retrospective gate for every subsequent phase

1. Audit the preceding phase against source, dependencies, tests, raw evidence and documentation. Record severities and classify each finding RESOLVED, DEFERRED, BLOCKED or ACCEPTED LIMITATION.
2. Remediate technical debt. Preserve original outputs and version every rerun. Assign deferred work to a phase.
3. Rerun regressions and affected experiments. Block advancement on unresolved engineering blockers regardless of earlier acceptance.
4. Implement only the newly approved scope.
5. Verify experimentally using the locked environment and preserve negative findings.
6. Document changes, exact commands, evidence, limitations and outstanding reviews.
7. Conduct a final acceptance audit against the approved gates and stop for next-phase approval. Separate engineering approval from human quality approval.
