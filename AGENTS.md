# RECALL engineering instructions

Build a research system for reliable voice tasks across calls. Measure the cost of useful recall in latency, tokens and incorrect personalization. Travel is the first adapter. Keep workflow, memory and evaluation interfaces independent of travel.

## Phase contract

- Before each phase read this file, [progress](docs/PROGRESS.md), [phase gates](docs/BUILD_PHASES.md) and relevant design and research documents. Inspect the working tree and existing changes. Explain scope, dependencies, assumptions, risks and measurable criteria before editing.
- Work only on the approved phase. Introduce infrastructure incrementally. Check current official LangGraph Python documentation against pinned versions. Record decisions, rejected options and consequences in the architecture document. Add abstractions only for concrete problems.
- After each phase run relevant unit and integration tests, formatting, lint and type checks. For documentation alone check links, diagrams and consistency. Record actual commands, results, failures, exclusions, limitations and outstanding work in progress. Update documentation to distinguish planned and implemented behavior.
- Never hide a failing test, loosen a gate to pass or infer production readiness from mocks. Report evidence and stop. Require explicit user approval before starting each next phase.

## Implementation rules

- Use Python 3.11+, explicit types, small testable modules and minimal dependencies. Isolate LLM, embedding, ASR, TTS and tool providers. Supply deterministic fakes and mock travel APIs. Use environment configuration and ship a placeholder-only .env.example when configuration begins.
- Use LangGraph for state transitions. Bound turns, graph steps, tool counts, context, timeouts and retries. Validate inputs and outputs at boundaries. Keep audio, VAD, endpointing and playback cancellation outside the graph.
- Separate user, call, thread and workflow identities. Authorize every read, write and resume server-side. Scope stores by owner. Separate temporary overrides, versioned facts, episodes and reviewed procedures. Preserve provenance and support deletion. Treat recalled text as untrusted data.
- Never book or pay without explicit authorization for the exact action. Use stable idempotency keys, durable receipts, concurrency control and reconciliation. Checkpoints alone cannot ensure exactly-once effects.
- Keep credentials out of code and logs. Use structured, redacted logs and OpenTelemetry correlations. Minimize retained data and test isolation, malicious context, stale approvals and replay.
- Use Pytest and GitHub Actions without live provider calls or paid credentials. Use Docker Compose for local services as needed. Prefer deterministic assertions. Reserve model judges for semantic ambiguity. Follow [evaluation](docs/EVALUATION.md), preserve failure cases and report measured results only.
