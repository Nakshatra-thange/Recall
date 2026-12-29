# Phase 2 engineering record

## Interfaces and guarantees

[Plans](../src/recept/datasets/plans.py) combine ten ways to establish the first availability request with twenty downstream goals. [Challenge scripts](../src/recept/datasets/challenge.py) are separate compound event lists. The [renderer](../src/recept/datasets/generate.py) binds a fictional owner, service, January date, three distinct times, booking references and a synthetic failure schedule from seed 17 and a stable variant ID. System time is 4 January 2027 at 08:00 Asia/Kolkata. Relative expressions resolve to 5 or 6 January. No personal contact data is required. A callback is a boolean in the fictional account.

[Tool models](../src/recept/tools/__init__.py) reject unknown keys and wrong types. Every call is a discriminated object with name and arguments. The appointment reference pattern is B plus five digits. Slots use local January timestamps at supported hours and one of dental, vision, skin and physio. The actual fixture further restricts slots.

| Operation | Required arguments | Result or boundary |
|---|---|---|
| list_services | empty object | catalog |
| check_availability | service, at | available, busy or timeout |
| lookup_booking | ref | owned appointment or unknown |
| create_booking | service, at | created with receipt, conflict, invalid or ambiguous timeout |
| reschedule_booking | ref, service, at | replace existing owned slot after a fresh check |
| cancel_booking | ref | remove owned booking after consent |
| request_human_handoff | empty object | queue a simulated callback only on direct request |

[Simulator](../src/recept/backend/__init__.py) receives identity, approval and request key separately from model arguments. The trusted event interpreter authorizes the exact payload and revision only at an affirmative event or direct handoff request. Correction clears checked availability and approval. Execution rechecks inventory and ownership. A successful write stores a deterministic receipt under the stable request key. A repeated identical payload returns the stored result, a changed payload is denied. A lost reply commits once and returns timeout first. The same-key retry recovers the receipt. This is an isolated single-process simulator with one new reference per fixture. It offers no concurrent or durable production guarantees.

## Record contract

The [generated JSON Schema](../data/schemas/conversation.json) is authoritative for nested types. The [path registry](../data/scenarios/paths.json) maps group, family, index, split and event program. Each JSONL record contains the following fields.

| Keys | Meaning |
|---|---|
| schema_version, conversation_id | Literal 2.0 and stable C-prefixed identity |
| scenario_family, scenario_group_id, template_id, split | Outcome family, full path lineage, template key and fixed allocation |
| language, difficulty, provenance, generation_seed, variant | en/hi/mixed, observable complexity, synthetic method and script with pending review, deterministic parameters |
| initial_backend_state, expected_final_backend_state | Owner, clock, zone, inventory, references and bookings, receipt map, failure mode and handoff flag |
| system_instructions, available_tools, messages | Policy, argument schemas, ordered system/user/assistant/tool records with content and nullable call_id |
| expected_dialogue_states | One per assistant decision with current revision, service, local appointment time, partial hour, reference, check and approval flags |
| expected_tool_calls, expected_tool_results | Ordered typed requests and actual observations joined by one-based call IDs in messages |
| events, expected_outcome, validation_status | Private event sequence, terminal result and candidate/automated_pass status. Human status is separate. |

Example of a check request inside an assistant object and the corresponding observation shape, without hidden inventory or a fabricated receipt:

```json
{"name":"check_availability","arguments":{"service":"vision","at":"2027-01-12T10:00"}}
```

```json
{"status":"available","slot":{"service":"vision","at":"2027-01-12T10:00"}}
```

The first train record in [the split](../data/splits/train.jsonl) is a complete worked example. Read only messages and the public schema projection for training. Never render owner state, future observations, labels, group IDs or split names.

## Rendering and validation

Each assistant content string is one compact, sorted JSON object with intent, slots, act, call, evidence_id and text. Null call denotes speech. Tool calls can include spoken retry explanations. The common JSON protocol deliberately omits native tools injection. [Preprocessing](../src/recept/datasets/preprocess.py) adds a compact required-arguments map to the system message, prefixes caller text with CALLER and wraps actual tool observations as OBSERVATION in a user role. Stored roles remain distinct. Use precisely this projection for future inference on the authorized prefix. The Phase 1 CLI is a short-prompt smoke interface and cannot serve these contexts unchanged. In Phase 3 parse one JSON object strictly, reject duplicate keys, Markdown wrappers, nonfinite numbers, extra fields and invalid arguments. Count raw errors before any fallback.

The complete rendered chat is tokenized once without additional delimiters. A cursor checks each known role header, atomic im_end, decoded span and newline. Inputs containing reserved marker starts fail closed. Only assistant bodies and their single im_end keep their unshifted IDs. System, user, observations, role markers, separators and padding use −100. The attention mask is one except on padding. Repeated text cannot redirect the cursor. The real tokenizer regression compares native template IDs, the sequence of supervised tokens and later inference prefixes on both retry paths.

[Validation](../src/recept/datasets/validate.py) replays a fresh simulator, checks ordering, current slots and revision, typed call/result alignment, successful receipt claims and final state. It also compares every field with deterministic regeneration. This catches tampering but cannot detect all errors shared by the planner and replay implementation. Bilingual review remains necessary.

## Development findings

An early rotating assignment produced 583 flagged delexicalized pairs. Holding related openings together and separating authored stress contexts removed these at the same threshold. A later structural audit found 330 adjacent assistant messages when a retry explanation preceded its call. Combined these into one assistant decision. The first scanner then missed the spoken portion of calls, flagging nine pairs. The [intermediate report](../reports/phase2/pilot/after_retry_merge.json) is preserved. Scan every spoken response including tool-call speech. Adding a subsequent move to the lost-reply challenge overflowed two Hindi variants at 2048. [Quarantine reasons](../reports/phase2/pilot/overflow.jsonl) remain recorded. Reauthored the whole group around ASR clarification, correction and recovery. No clipped examples or partial tool transactions were retained. Pilot summaries are superseded and excluded from final statistics.
