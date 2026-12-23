# E5 · single changes to D

Each row uses the same 36 stories and deterministic reader. Retained counts delivered positive source IDs out of 24. Wrong counts citations of present forbidden IDs. Total is mean online ms, excluding history ingestion.

| Change | Success | Retained | Wrong | Mean evidence tokens | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Full |32|22|1|38.33|6.84|
| Suppress facts |14|2|0|14.44|6.93|
| Suppress episodes |30|19|1|23.89|5.00|
| Arrival order |31|22|2|38.31|7.90|
| Lexical episodes |33|22|1|47.00|7.03|
| Keep duplicates |32|22|1|39.78|6.56|
| All active records |33|22|1|63.50|14.93|
| Remove cap |32|22|1|38.33|7.55|

[Raw paired trials](../eval/runs/E5/raw.jsonl) show the loss of keyed search and preference defaults when semantic evidence is hidden. Without episodes the two useful episode answers disappear. Arrival order admits a late old budget. Lexical-only ranking and returning all active records each recover the multi-city comparison by bypassing hybrid city filtering. That change bundles ranking and candidate eligibility, so the gain cannot be attributed solely to weights. The all-record variant still computes a query embedding. Consolidation removes one redundant search without changing the answer. No D evidence exceeded the cap. This is a null comparison for budgeting. The timings are noisy and do not quantify storage savings.
