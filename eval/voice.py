import asyncio
import json
import math
import os
from collections import defaultdict
from pathlib import Path
from statistics import median

from recall.durable.service import Service
from recall.durable.storage import uid
from recall.memory.flow import Memory
from recall.memory.repository import RAM
from recall.voice.bridge import Bridge
from recall.voice.pipeline import Pipeline, Tones, tone


async def evaluate() -> None:
    counts: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    samples: dict[str, list[float]] = defaultdict(list)

    def check(k: str, ok: bool) -> None:
        counts[k][0] += int(ok)
        counts[k][1] += 1

    if not os.getenv("RECALL_DB_TEST"):
        raise ValueError("enable isolated test DB")
    for c in json.loads(Path("eval/voice-v1.json").read_text()):
        m = Memory(RAM())
        user = uid()

        def call(
            owner: str = user,
            memory: Memory = m,
            durable: bool = bool(c.get("durable")),
        ) -> Bridge:
            return Bridge(owner, memory, Service(memory, True) if durable else None)

        b = call()
        if b.service:
            await b.service.setup()
        for i, line in enumerate(c["lines"]):
            if i and c.get("new_call") or line == "continue":
                b.close()
                b = call()
            f = Tones(line)
            p = Pipeline(b, f, f, f, f)
            hit = i == 0 and c.get("interrupt")
            t = await p.run(
                uid(), [tone, bytes(320)], 1, on_frame=p.barge if hit else None
            )
            assert t
            if hit:
                check("barge", len(p.frames) == 1 and "stop" in t.times)
            if line == "yes":
                check(
                    "ambiguous_blocked",
                    b.status == "AWAITING_APPROVAL" and "No approval" in t.response,
                )
            for k, v in t.event()["latency"].items():
                group = (
                    "durable"
                    if c.get("durable")
                    else "tool"
                    if "tool_start" in t.times
                    else "ordinary"
                )
                samples[group + "." + k].append(v)
        assert t
        ok = c["expected"] in t.response
        for k, v in c.get("slots", {}).items():
            match = t.panel["trip"][k] == v
            check("slot", match)
            ok = ok and match
        check("task", ok)
        if c["case"] in ("recall", "correction", "approval"):
            check(c["case"], ok)
    print(
        json.dumps(
            {
                "counts": counts,
                "ms": {
                    k: {
                        "n": len(v),
                        "p50": round(median(v), 3),
                        "p95": sorted(v)[math.ceil(0.95 * len(v)) - 1],
                    }
                    for k, v in samples.items()
                },
            },
            indent=2,
        )
    )
    if any(n != d for n, d in counts.values()):
        raise RuntimeError("fixture failed")


if __name__ == "__main__":
    asyncio.run(evaluate())
