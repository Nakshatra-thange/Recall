"""Destructive process faults confined to synthetic workflows in recall_test."""

import asyncio
import json
import os
import sys
from contextlib import ExitStack
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from langgraph.checkpoint.memory import InMemorySaver

from recall.durable.service import Service
from recall.durable.storage import Data, Run, connect, digest, one, uid
from recall.memory.flow import Memory
from recall.memory.repository import RAM

fixture = json.loads(Path("eval/durable-v1.json").read_text())


class Bare(Run):
    """Same approval gate and idempotent provider. No durable intent or receipt lookup on restart."""

    async def dispatch(self, p: Data) -> Data:
        if not self.test:
            raise PermissionError()
        self.hit("before_ledger")
        key = digest([self.w["workflow_id"], p["approval_id"], p["fingerprint"]])
        self.hit("after_ledger")
        self.hit("before_provider")
        async with await connect(True) as provider:
            receipt = await one(
                provider,
                "INSERT INTO simulated_receipts(key,fingerprint,reference) VALUES(%s,%s,%s) ON CONFLICT(key) DO UPDATE SET key=excluded.key RETURNING reference",
                key,
                p["fingerprint"],
                "SIM-" + uid(),
            )
        self.hit("after_provider")
        self.hit("after_success")
        return {
            "status": "COMPLETED",
            "reference": receipt["reference"],
            "message": "simulated acknowledgement",
            "approval": {},
        }


def setup(arm: str, stack: ExitStack) -> Service:
    if arm == "local":
        saver = InMemorySaver()
        stack.enter_context(patch.object(saver, "reads", [], create=True))
        stack.enter_context(patch("recall.durable.service.Saver", return_value=saver))
    if arm != "ledger":
        stack.enter_context(patch("recall.durable.service.Run", Bare))
    return Service(Memory(RAM()), True)


async def approve(s: Service, u: str, w: str, point: str) -> tuple[str, Data]:
    state = await s.call(u, "select", w, "1")
    p = state["approval"]
    key = digest([w, p["approval_id"], p["fingerprint"]])
    try:
        await s.call(uid(), "approve", w, p["approval_id"])
    except PermissionError:
        pass
    else:
        raise AssertionError("owner breach")
    if point:
        print(key, flush=True)
    return key, await s.call(u, "approve", w, p["approval_id"], crash=point)


async def child(arm: str, u: str, point: str) -> None:
    with ExitStack() as stack:
        s = setup(arm, stack)
        created = await s.call(
            u,
            "create",
            arg=fixture["request"],
            crash=point if "checkpoint" in point else "",
        )
        await approve(s, u, created["workflow_id"], point)


async def measure(arm: str, point: str) -> Data:
    u = uid()
    proc = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "eval.recovery",
        arm,
        u,
        point,
        stdout=asyncio.subprocess.PIPE,
    )
    raw, _ = await asyncio.wait_for(proc.communicate(), 35)
    if proc.returncode != 73:
        raise RuntimeError(point)
    key = raw.decode().strip()
    with ExitStack() as stack:
        s = setup(arm, stack)
        t = perf_counter()
        try:
            state = await s.call(u, "resume")
        except ValueError as e:
            if arm != "local" or str(e) != "missing checkpoint":
                raise
            state = {"status": "LOST"}
        latency = (perf_counter() - t) * 1000
        if "checkpoint" in point:
            key, state = await approve(s, u, state["workflow_id"], "")
        async with await connect(True) as db:
            n = (
                await one(
                    db, "SELECT count(*) AS n FROM simulated_receipts WHERE key=%s", key
                )
            )["n"]
            a = await one(db, "SELECT attempts FROM actions WHERE key=%s", key)
        uncertain = point in ("after_provider", "after_success")
        return {
            "arm": arm,
            "case": point,
            "ok": state["status"] == "COMPLETED" and n == 1,
            "status": state["status"],
            "recovery": round(latency, 3),
            "effects": n,
            "duplicates": max(n - 1, 0),
            "owner_rejected": True,
            "lost": state["status"] == "LOST"
            or (arm == "local" and point == "after_checkpoint"),
            "unresolved": uncertain and state["status"] != "COMPLETED",
            "attempts": a.get(
                "attempts", int(uncertain) + int(state["status"] == "COMPLETED")
            ),
        }


async def main() -> None:
    if os.getenv("RECALL_DB_TEST") != "1":
        raise ValueError("test database required")
    if len(sys.argv) == 4:
        await child(*sys.argv[1:])
        return
    await Service(Memory(RAM()), True).setup()
    path = Path(sys.argv[1])
    done = (
        {(x["arm"], x["case"]) for x in map(json.loads, path.read_text().splitlines())}
        if path.exists()
        else set()
    )
    with path.open("a") as out:  # noqa: ASYNC230 - serial audit log
        arms = ["local", "checkpoint", "ledger"]
        for point in fixture["crashes"]:
            for arm in arms:
                if (arm, point) not in done:
                    print(json.dumps(await measure(arm, point)), file=out, flush=True)
            arms = arms[1:] + arms[:1]


if __name__ == "__main__":
    asyncio.run(main())
