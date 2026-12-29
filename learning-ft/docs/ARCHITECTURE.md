# Proposed architecture

All interfaces are planned. Start with local files and in-process typed functions. Training consumes immutable examples. Runtime sees only authorized observations. Evaluation owns gold and can substitute either a recorded prediction or a model.

## 1. Complete system

```mermaid
flowchart LR
  Author[Scenario author] --> Validate[Validate and group]
  Validate --> Train[Train and validation manifests]
  Train --> Prep[Preprocessing]
  Registry[Model registry] --> Prep
  Prep --> Engine[Training engines]
  Config[Run config] --> Engine
  Engine --> Store[Checkpoint store]
  Store --> Serve[Model serving]
  Registry --> Serve
  Validate --> Vault[Sealed evaluation fixtures]
  Vault --> Runner[Evaluation runner]
  Runner --> Runtime[Dialogue graph]
  Voice[Voice gateway] --> Runtime
  Runtime --> Serve
  Runtime --> Tools[Validated tools]
  Tools --> Sim[Booking simulator]
  Sim --> Runner
  Runner --> Track[Run records]
  Engine --> Track
  Track --> Report[Tables and plots]
```

The simulator-to-runner edge is a read-only audit channel. Sealed fixtures open only in Phase 9. Earlier runners use validation. No gold labels enter serving.

## 2. Offline training

```mermaid
flowchart TD
  Manifest[Train manifest and revision] --> Batch[Masked batches]
  Batch --> Manual[Manual PyTorch loop]
  Batch --> HF[Hugging Face Trainer]
  Base[Full or LoRA or NF4 plus LoRA] --> Manual
  Base --> HF
  Manual --> Save[Atomic checkpoint and run log]
  HF --> Save
  Save --> Dev[Validation and reload checks]
  Dev --> Candidate[Frozen candidate]
```

ModelSpec resolves revision, dtype, tokenizer hash, template, context limit and allowed projections. Both engines consume the same Batch IDs, attention masks and labels and return checkpoint references and measured counters. Compare one dropout-free update on a tiny fixture before comparing runs. DPO uses paired completion masks and immutable reference scores keyed by parent and token hash. Store checkpoint digests and finalize by atomic rename. Restore only compatible manifests.

## 3. One adapted decoder block

```mermaid
flowchart LR
  X[Input] --> N[RMSNorm]
  N --> W[Frozen Q and V]
  N --> A[Dropout then A then B then scale]
  W --> Sum[Add corresponding projections]
  A --> Sum
  N --> K[Key projection]
  Sum --> Att[Rotary Q and K then causal attention]
  K --> Att
  Att --> Out[Output projection]
  Out --> R[Residual add]
  X --> R
  R --> F[RMSNorm and gated MLP]
  F --> Z[Residual add]
  R --> Z
```

Q and V have independent adapter pairs. Full SFT removes the side branches and unfreezes the base. See [dimensions](ML_FOUNDATIONS.md).

## 4. Preprocessing

```mermaid
flowchart LR
  Record[Validated conversation] --> Split[Separate private labels]
  Split --> Format[Render pinned template]
  Format --> Tokens[Token IDs and offsets]
  Format --> Spans[Assistant and EOS spans]
  Tokens --> Mask[Align labels and ignore other positions]
  Spans --> Mask
  Mask --> Check{Boundaries valid}
  Check -->|Yes| Batch[Pad and batch]
  Check -->|No| Reject[Quarantine and log]
```

## 5. Evaluation

```mermaid
flowchart LR
  Cases[Manifest] --> Replay[Gold prefix replay]
  Cases --> Roll[Interactive text or audio]
  Replay --> Raw[Raw proposals]
  Roll --> Raw
  Roll --> Audit[Receipts and timing events]
  Raw --> Score[Deterministic scorer]
  Audit --> Score
  Gold[Private assertions] --> Score
  Score --> Review[Ambiguity review]
  Review --> Stats[Paired intervals and error plots]
```

Runner.run(case, policy, seed) returns an immutable trace. Scorer.score(trace, gold) returns additive counts and failure IDs. Reports include quality versus memory plots, language slices, latency distributions and paired disagreements.

## 6. Runtime sequence

```mermaid
sequenceDiagram
  participant U as Caller
  participant G as Dialogue graph
  participant M as Model server
  participant V as Tool validator
  participant S as Simulator
  U->>G: Request or correction
  G->>M: Authorized history and schema
  M-->>G: Proposed JSON decision
  G->>V: Parsed action and server context
  alt Missing fields or current consent
    V-->>G: Clarify or request exact approval
    G-->>U: Read back current terms
  else Authorized operation
    V->>S: Checked arguments and stable key
    alt Known result
      S-->>V: Availability or receipt
    else Unknown write status
      V->>S: Reconcile by key
      S-->>V: Receipt or unresolved
    end
    V-->>G: Validated observation
    G->>M: Observation as data
    M-->>G: Proposed grounded response
    G-->>U: Verified wording or safe handoff
  end
```

Each approval reply starts another bounded turn. Reads need ownership but no mutation consent. A no-call response goes directly to response validation. A malformed proposal produces a recorded failure and safe fallback. Use [LangGraph Python](https://docs.langchain.com/oss/python/langgraph/graph-api) StateGraph nodes and conditional edges for parse, clarify, validate, execute, reconcile and respond. Parent lock [1.3.6](https://pypi.org/project/langgraph/1.3.6/) exposes add_node, add_conditional_edges and compile. Recheck when RECEPT pins its own version. Enforce [limits](EXPERIMENT_PROTOCOL.md) independently of model instructions.

Serve.generate(request) accepts a bounded rendered prefix and yields tokens plus timing, never credentials. Tools are lookup, availability, book, reschedule, cancel and status. Server supplies tenant, user, call, thread and workflow IDs. Authorize reads, writes and resume against owner. A mutation binds explicit consent to exact operation, appointment, service, provider, time, zone, revision and expiry. Corrections invalidate it. Validate input and output schemas and evidence freshness. Atomically check inventory version, apply the delta and store a durable receipt under a stable owner/workflow/action-revision key. Reuse with changed payload fails. Reconcile before any retry. Unresolved status goes to review. Graph checkpoints cannot guarantee exactly-once effects.

## 7. Cascaded voice

```mermaid
flowchart LR
  Mic[Caller frames] --> VAD[VAD and endpointing]
  VAD --> ASR[Streaming ASR]
  ASR -->|Final transcript| Graph[Dialogue graph]
  Graph --> LLM[Model serving]
  LLM --> Graph
  Graph --> Backend[Validated simulator tools]
  Backend --> Graph
  Graph -->|Verified text| TTS[Streaming TTS]
  TTS --> Buffer[Playback queue]
  Buffer --> Speaker[Client audio]
  VAD -->|Barge in| Cancel[Cancel stale generation]
  Cancel --> Buffer
  Cancel --> TTS
  Cancel --> Graph
```

Increment generation ID on interruption. Discard late chunks and reconcile in-flight effects even after playback stops. Audio stays outside graph checkpoints. Correlate redacted OpenTelemetry events by run, case, turn and generation. Keep synthetic traces access-controlled with deletion and retention rules. Store no personal memory.

## Decisions in context

Choose common JSON over native tool templates to isolate model behavior at the cost of native optimization. Prefer a simulator over live integration for replayable faults, limiting ecological validity. Keep dual engines for gradient inspection despite parity work. Use the cascade over native speech to isolate ASR errors at the cost of added latency. See [decision records](DECISIONS.md).

## Phase 1 implemented slice

Only registry → tokenizer → frozen local model → token selection → report and CLI exists. Engine.generate accepts typed messages and Settings, returning GenerationResult. There is no graph or tool execution yet. Local checksums favor reproducibility over automatic downloads. Direct token timing favors inspectability over batched throughput. See [implementation notes](PHASE1_IMPLEMENTATION.md) for interfaces, caveats and measurement boundaries.

## Phase 2 implemented slice

A [typed simulator and scripted dialogue interpreter](PHASE2_IMPLEMENTATION.md) now feed the offline dataset and mask pipeline. Pydantic state, pinned tokenizer and local hashed JSONL files suffice. A database and LangGraph runtime remain deferred to demonstrated runtime needs. The simulator does not dispatch real actions. Only a verified scripted event can supply approval. The engine's short Phase 1 CLI limits remain in place. See [coverage and limitations](../reports/phase2/REPORT.md).

## Amendment 01 · Dataset 2.1

Separate authored programs, rendered variants, replay-derived fingerprints and statistical analysis in recept.diversity. Reuse the simulator and validator to maintain the v2 safety contract. Reject opening-only partitioning because it leaked complete continuations. Holding out whole action routes trades finer split balance for stronger separation and fewer independent units. [Design and evidence](amendments/PHASE2_AMENDMENT_01.md).

## Amendment 02A review boundary

The read-only [linguistic audit](amendments/PHASE2_AMENDMENT_02A.md) produces separate training samples. Static HTML uses browser-local drafts and JSONL export. This avoids a service and network dependency but makes backups necessary. Python validates against the sample and original train rows. Digests detect content drift without proving reviewer identity.
