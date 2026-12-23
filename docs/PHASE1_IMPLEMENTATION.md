# Phase 1 implementation

[Agent.turn](../src/recall/agent/graph.py) accepts a synthetic user, thread, text and debug flag asynchronously. It compiles once per Agent instance and streams updates per invocation. The CLI reuses that instance. The clock is sampled once per turn. Demo time is 20:00 UTC on December 23, 2026, already December 24 in Kolkata.

## Executable paths

```mermaid
flowchart TD
 START --> interpret
 interpret -->|search or correction| validate
 interpret -->|existing option| plan
 interpret -->|general or unclear| END
 validate -->|missing or invalid| clarify
 clarify --> END
 validate -->|complete| plan
 plan -->|one validated call| execute
 plan -->|rejected| END
 execute -->|ToolNode outcome| review
 execute -->|duplicate| END
 review -->|first transient failure| execute
 review -->|permanent or exhausted| END
 review -->|valid result| respond
 respond --> END
```

Any node can terminate on the step guard or input validation failure. The shared wrapper adds timing and appends the final reply. Interpret combines intent classification and patch extraction because both come from one structured Decision. A correction follows the validation path after replacing only explicitly supplied fields. A new task starts from an empty Trip. Ambiguous changes leave the trip intact. A search clears selections and rows before validation, even when the same query is repeated across turns.

## Data boundaries

[State](../src/recall/agent/state.py) separates messages, intent, trip, missing fields, results and selected ID from request identity, local date, tool plan, counters, error, response, status and latest event. Trip and options are JSON-compatible dictionaries validated by Pydantic at boundaries. Only messages accumulate, keeping the last 20 strings. The model receives current text and structured trip. Each turn resets execution fields. User input is limited to 1,000 characters.

[Trip](../src/recall/domain/travel.py) requires mode, distinct endpoints and a nonpast date for dispatch. Passenger count, departure period and per-person INR ceiling remain optional. Omitted patch keys preserve values. Explicit null clears them. Runtime dependencies include the model, clock, saver, ToolNode and test fault queue. None belongs in state. There is no cross-thread memory.

## Dispatch and recovery

The [provider](../src/recall/providers/mock.py) returns one proposed call. Plan compares the validated call to the independently derived name and arguments. Execute sends a structured AIMessage into [ToolNode](../src/recall/tools/travel.py). Search uses search_flights or search_trains. Follow-ups use get_flight_details, get_train_details or check_availability. Option IDs are local to the latest result set. A validated detail replaces the corresponding row. Empty searches end with an explicit empty response.

The default tool deadline is 0.5 seconds per attempt. Timeout and Temporary permit one retry. Invalid results and permanent errors stop. Terminal failures clear results. There is no exactly-once guarantee. A single synthetic fault queue is consumed in invocation order per Agent. Use independent instances for fault experiments.

## Evidence and limits

- [Recorded origin correction](phase1-correction.jsonl) follows interpret → validate → plan → execute → review → respond. There is one dispatch and no retry.
- Missing date follows interpret → validate → clarify. Timeout follows interpret → validate → plan → execute → review → execute → review. See [per-turn results](phase1-results.jsonl).
- InMemorySaver retains intermediate snapshots until reset or process exit. The active message window does not bound total checkpoint storage. Inspect reads the latest snapshot. Reset deletes that key and the last trace.
- The CLI trusts a local identity and runs turns serially. There is no authentication, concurrent writer protection, live inventory, unrestricted language understanding or durable storage. Avoid sensitive input. The local synchronous model is intended only for bounded pattern matching.
