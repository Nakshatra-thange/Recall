"""Run only against recall_test. Run from project root with PYTHONPATH=src."""

import asyncio
import json
import os
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean, median
from time import perf_counter
from typing import Any

from recall.durable.service import Service
from recall.durable.storage import Data, connect, one, uid
from recall.memory.flow import Memory
from recall.memory.repository import RAM

dataset = json.loads(Path("eval/durable-v1.json").read_text())
metrics: dict[str, list[int]] = defaultdict(lambda: [0, 0])
samples: dict[str, list[float]] = defaultdict(list)
cases: list[Data] = []


def check(label: str, passed: bool) -> None:
    metrics[label][0] += int(passed)
    metrics[label][1] += 1


def service() -> Service:
    return Service(Memory(RAM()), True)


async def invoke(s: Service, *args: Any, **kw: Any) -> Data:
    start = perf_counter()
    r = await s.call(*args, **kw)
    if args[1] in ("resume", "recover"):
        samples["resume_ms"].append((perf_counter() - start) * 1000)
    for name in ("read_ms", "write_ms"):
        samples[name].extend(r.get(name, []))
    return r


async def worker(user: str, point: str, w: str, arg: str) -> None:
    proc = await asyncio.create_subprocess_exec(
        sys.executable, "-m", "recall.durable.worker", user, point, w, arg
    )
    code = await asyncio.wait_for(proc.wait(), 35)
    if code != (0 if point == "interrupt" else 73):
        raise RuntimeError(point)


async def run() -> None:
    if not os.getenv("RECALL_DB_TEST"):
        raise ValueError("enable test database")
    await service().setup()
    for point in [*dataset["outcomes"], *dataset["crashes"]]:
        u = uid()
        s = service()
        w = ""
        p = ""
        request = dataset["request"]
        early = "checkpoint" in point
        crash = point in dataset["crashes"]
        if early:
            await worker(u, point, "", request)
            state = await invoke(s, u, "resume")
            w = state["workflow_id"]
            if not state["options"]:
                raise ValueError("search not recovered")
        else:
            w = (await invoke(s, u, "create", arg=request))["workflow_id"]
        if point == "success":
            await worker(u, "interrupt", w, "")
        else:
            await invoke(
                s, u, "select", w, "1", fault="expired" if point == "expired" else ""
            )
        s = service()
        paused = await invoke(s, u, "resume", w)
        check(
            "cross_session", bool(paused["interrupt_id"]) and paused["workflow_id"] == w
        )
        p = paused["approval"]["approval_id"]
        try:
            await s.call(uid(), "approve", w, p)
        except PermissionError:
            check("owner_rejection", True)
        else:
            check("owner_rejection", False)
        async with await connect(True) as db:
            check(
                "no_unauthorized_action",
                not await one(db, "SELECT 1 FROM actions WHERE workflow_id=%s", w),
            )
        if crash and not early:
            await worker(u, point, w, p)
            r = await invoke(service(), u, "recover", w)
        else:
            r = await invoke(s, u, "approve", w, p, fault=point)
        expected = dataset["outcomes"].get(point, "COMPLETED")
        if point == "changed":
            try:
                await s.call(u, "approve", w, p)
            except ValueError:
                check("stale", r["status"] == "AWAITING_APPROVAL")
            else:
                check("stale", False)
        if point == "expired":
            check("stale", r["status"] == "EXPIRED")
        if point == "unknown":
            r = await invoke(s, u, "recover", w)
            check("unknown_held", r["status"] == "RECONCILING")
        async with await connect(True) as db:
            count = (
                await one(
                    db,
                    "SELECT count(*) n FROM actions JOIN simulated_receipts USING(key) WHERE workflow_id=%s",
                    w,
                )
            )["n"]
            reg = await one(
                db, "SELECT status,checkpoint FROM workflows WHERE workflow_id=%s", w
            )
        events = (await s.call(u, "events", w))["events"]
        if point in ("success", "after_provider"):
            Path("docs/trace-" + point + ".jsonl").write_text(
                "".join(json.dumps(e) + "\n" for e in events)
            )
        nodes = sum("started" in e for e in events)
        if point == "success":
            baseline = nodes
        ok = r["status"] == expected and count == int(expected == "COMPLETED")
        check("scenario", ok)
        check(
            "registry_consistency",
            reg["status"] == r["status"] and reg["checkpoint"] == r["checkpoint_id"],
        )
        check("no_duplicate", count <= 1)
        check("completion_all", r["status"] == "COMPLETED")
        if expected == "COMPLETED":
            check("eligible_completion", ok)
        if point in ("after_provider", "after_success", "timeout_after"):
            check(
                "reconciliation",
                ok
                and any(
                    e.get("reconciliation") == "verified simulated receipt"
                    for e in events
                ),
            )
        if crash:
            check("crash_recovery", ok)
            samples["extra_started_nodes"].append(nodes - baseline)
            samples["recovery_nodes"].append(
                r["steps"] if not early else state["steps"]
            )
        cases.append(
            {"case": point, "status": r["status"], "effects": count, "nodes": nodes}
        )
    out = {
        "metrics": metrics,
        "timing": {
            k: {"n": len(v), "mean": round(mean(v), 3), "median": round(median(v), 3)}
            for k, v in samples.items()
        },
        "cases": cases,
    }
    print(json.dumps(out, indent=2))
    if any(n != d for k, (n, d) in metrics.items() if k != "completion_all"):
        raise RuntimeError("evaluation failure")


if __name__ == "__main__":
    asyncio.run(run())
