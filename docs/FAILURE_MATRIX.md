# Observed recovery matrix

The [worker](../src/recall/durable/worker.py) exits with os._exit(73) in a separate interpreter. The parent requires that exact code. The first two cases kill creation. The other five terminate approval execution after a successful search and selection. Counts below cover the full [evaluation](../eval/durable-results.json), including subsequent deliberate approval in the first two cases.

| Kill point | Last durable evidence | Expected and observed recovery | Effects | Limit |
| --- | --- | --- | ---: | --- |
| before_checkpoint | Registry input, no head | Rebuild search, select and approve | 1 | Requires initial input retention |
| after_checkpoint | Search saved, registry behind | Project saved result without repeating search, then select and approve | 1 | Registry can temporarily read CREATED |
| before_ledger | Accepted decision, no action | Revalidate and create intent | 1 | Approval must remain valid |
| after_ledger | READY row, zero attempts | Reuse reserved key | 1 | Changed terms fail closed |
| before_provider | READY immediately before dispatch claim | Claim first attempt once | 1 | Separate hook, same durable state as previous row |
| after_provider | SENT and committed simulated receipt | Lookup receipt and settle, no second dispatch | 1 | Requires queryable provider key |
| after_success | Local success, graph head behind | Verify same receipt and finish graph | 1 | Receipt must remain available |

Early crash tests also assert zero effects immediately after restoring the search. The approved crash cases assert a single provider attempt. Loss after a SENT claim without a receipt is intentionally unresolved because absence alone cannot establish non-execution.

| Other injected condition | Expected and observed result | Effects |
| --- | --- | ---: |
| Quote timeout | Retry the safe read once, await approval | 0 |
| Expiration or rejection | Expired or cancelled | 0 |
| Price change | New approval required. The evaluator stops there. A test approves the replacement separately | 0 before renewed approval |
| Inventory withdrawn | Failed | 0 |
| Known transient refusal or pre-execution timeout | Confirm absence and succeed on attempt two | 1 |
| Timeout after provider commit | Verify receipt | 1 |
| Permanent failure | Failed, no retry | 0 |
| Unknown with no receipt | RECONCILING even after recovery request | 0 observed |
| Delayed receipt in separate integration test | Resolve hold without another dispatch | 1 |

The timeout cases inject deterministic outcomes rather than causing a network partition. These tests terminate application processes, not the PostgreSQL server. They do not prove failover, storage durability under power loss or exactly-once delivery.
