import json
import os
from datetime import date
from pathlib import Path
from time import perf_counter

from recall.domain.travel import Trip
from recall.voice.model import Apple, Remote

model = Apple() if os.getenv("RECALL_APPLE_BIN") else Remote()
for line, gold in json.loads(Path("eval/llm-dev-v1.json").read_text()):
    start = perf_counter()
    try:
        if "slot" in gold:
            out = model.preference(line).model_dump()
        else:
            decision = model.interpret(
                line,
                Trip(destination="Goa") if line.startswith("Actually") else Trip(),
                date(2026, 12, 23),
            )
            out = decision.patch.model_dump(exclude_unset=True)
        print(
            json.dumps(
                {
                    "expected": gold,
                    "got": out,
                    "match": gold == out,
                    "seconds": round(perf_counter() - start, 3),
                }
            ),
            flush=True,
        )
    except ValueError:
        print(
            json.dumps({"expected": gold, "match": False, "error": "unverified"}),
            flush=True,
        )
