import asyncio
import json
import sys
from collections import defaultdict
from datetime import timedelta
from pathlib import Path
from statistics import mean
from time import perf_counter

from recall.agent.graph import Agent
from recall.memory.flow import Memory
from recall.memory.policy import extract, record
from recall.memory.repository import RAM
from recall.scenarios import clock


async def evaluate(split: str) -> None:
    if split not in ("dev", "heldout"):
        raise ValueError()
    metrics: dict[str, list[int]] = defaultdict(lambda: [0, 0])

    def score(name: str, n: int, d: int = 1) -> None:
        metrics[name][0] += n
        metrics[name][1] += d

    times: dict[str, list[float]] = defaultdict(list)
    for line in Path(f"eval/{split}-v1.jsonl").read_text().splitlines():
        c = json.loads(line)
        u = c["user"]
        repo = RAM()
        memory = Memory(repo)
        agent = Agent(memory=memory, clock=clock)
        ids = {}
        for key, value in c["initial"].items():
            owner = u if key == "expired" else "other"
            r = record(
                owner,
                extract("I prefer morning", "seed", key, []),
                clock() - timedelta(days=2),
            )
            r.content = value
            if key == "expired":
                r.expires = clock() - timedelta(days=1)
            repo.write(owner, r)
            ids[key] = r.id
        for i, text in enumerate(c["previous"]):
            alias = f"p{i}"
            await agent.turn(u, alias, text)
            for history in repo.rows.values():
                for row in history:
                    if row.thread == alias:
                        ids[alias] = row.id
        start = perf_counter()
        result = await agent.turn(u, "current", c["request"])
        times["graph_ms"].append((perf_counter() - start) * 1000)
        s = memory.last[u, "current"]
        times["read_path_ms"].append(s.read_ms)
        if s.write_ms:
            times["write_ms"].append(s.write_ms)
        times["estimated_tokens"].append(
            len(json.dumps(s.context).encode()) if s.context else 0
        )
        actual = {r.slot: r.content for r, _ in repo.read(u, "semantic", clock())}
        got = set(s.retrieved)
        expected = {ids[x] for x in c["retrieve"]}
        forbidden = {ids[x] for x in c["forbidden"]}
        score("precision@3", len(got & expected), len(got))
        score("recall@3", len(got & expected), len(expected))
        score(
            "unauthorized", bool(got & {ids["foreign"]}) if "foreign" in ids else False
        )
        score("forbidden", bool(got & forbidden))
        ok = actual == c["active"]
        op = s.operation == c["operation"]
        task = all(result["trip"][k] == v for k, v in c["task"].items())
        score("operation", op)
        score(
            "extraction_precision",
            op and ok and s.operation != "NOOP",
            int(s.operation != "NOOP"),
        )
        score(
            "extraction_recall",
            op and ok and c["operation"] != "NOOP",
            int(c["operation"] != "NOOP"),
        )
        if c["task"]:
            score("incorrect_personalization", not task)
        if c["case"] in ("recall", "episode"):
            score(
                "cross_session",
                task
                and expected == got
                and (c["case"] != "episode" or "Historical" in result["response"]),
            )
        if c["case"] in ("update", "delete", "expired", "deleted"):
            score(
                c["case"] if c["case"] in ("update", "delete") else "temporal",
                task and ok and expected == got,
            )
        success = (
            ok and op and task and expected == got and result["status"] == c["outcome"]
        )
        score("outcome", success)
        if not success:
            print("failed", c["case"], result["status"], s.operation)
    print(
        json.dumps(
            {
                "split": split,
                "metrics": metrics,
                "mean_and_n": {
                    k: [round(mean(v), 3), len(v)] for k, v in times.items()
                },
            }
        )
    )
    if metrics["outcome"][0] != metrics["outcome"][1]:
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(evaluate(sys.argv[1]))
