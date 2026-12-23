import asyncio
from pathlib import Path
from typing import Any

from langchain_core.runnables import RunnableConfig
from langgraph.types import Command

from recall.durable.graph import build
from recall.durable.storage import Data, Run, Saver, connect, one, uid
from recall.memory.flow import Memory
from recall.memory.repository import scope

OPEN = ("COLLECTING_INFORMATION", "AWAITING_SELECTION")
TERMINAL = ("CANCELLED", "FAILED", "EXPIRED", "COMPLETED")
ALLOWED = {
    "create": ("CREATED",),
    "edit": (*OPEN, "AWAITING_APPROVAL"),
    "select": ("AWAITING_SELECTION",),
    "cancel": (*OPEN, "AWAITING_APPROVAL"),
    "modify": ("AWAITING_APPROVAL",),
    "approve": ("AWAITING_APPROVAL",),
    "reject": ("AWAITING_APPROVAL",),
}


def config(thread: str, checkpoint: str = "") -> RunnableConfig:
    return {
        "configurable": {
            "thread_id": thread,
            **({"checkpoint_id": checkpoint} if checkpoint else {}),
        },
        "recursion_limit": 12,
    }


class Service:
    def __init__(self, memory: Memory, test: bool = False):
        self.memory = memory
        self.test = test
        self.session = uid()

    async def setup(self) -> None:
        async with await connect(self.test) as db:
            await db.execute("SELECT pg_advisory_lock(8023419)")
            await db.execute(
                (
                    Path(__file__).parents[3] / "migrations/002_workflows.sql"
                ).read_text(),
                prepare=False,
            )
            await Saver(db).setup()

    async def call(
        self,
        user: str,
        op: str,
        wid: str = "",
        arg: str = "",
        *,
        version: int | None = None,
        fault: str = "",
        crash: str = "",
        session: str = "",
    ) -> Data:
        scope(user, "semantic")
        if not self.test and (fault or crash):
            raise PermissionError()
        if len(arg) > 1000:
            raise ValueError("oversized request")
        async with (
            asyncio.timeout(30),
            await connect(self.test) as db,
            await connect(self.test) as cpdb,
        ):
            if op == "tasks" or (op == "resume" and not wid):
                rows = await (
                    await db.execute(
                        "SELECT workflow_id,status,version,stage FROM workflows WHERE owner=%s AND NOT(status=ANY(%s)) ORDER BY created",
                        (user, list(TERMINAL)),
                    )
                ).fetchall()
                if op == "tasks" or len(rows) != 1:
                    return {
                        "message": "Specify workflow ID"
                        if rows
                        else "No active workflows",
                        "tasks": rows,
                    }
                wid = rows[0]["workflow_id"]
            if op == "create":
                if not arg.strip():
                    raise ValueError("request required")
                wid = uid()
                await db.execute(
                    "INSERT INTO workflows(workflow_id,owner,thread_id,initial_input) VALUES(%s,%s,%s,%s)",
                    (wid, user, uid(), arg),
                )
            if not await one(
                db,
                "SELECT 1 FROM workflows WHERE owner=%s AND workflow_id=%s",
                user,
                wid,
            ):
                raise PermissionError("workflow unavailable")
            await db.execute("SELECT pg_advisory_lock(hashtextextended(%s,1))", (wid,))
            w = await one(
                db,
                "SELECT * FROM workflows WHERE owner=%s AND workflow_id=%s",
                user,
                wid,
            )
            run = Run(db, w, session or self.session, self.test, fault, crash)
            saver = Saver(cpdb)
            graph = build(run, saver, self.memory)
            cfg = config(w["thread_id"])
            if op == "actions":
                return {
                    "action": {
                        k: v for k, v in (await run.action()).items() if k != "key"
                    }
                }
            if op == "events":
                return {
                    "events": [
                        r["details"]
                        for r in await (
                            await db.execute(
                                "SELECT details FROM workflow_events WHERE workflow_id=%s ORDER BY seq",
                                (wid,),
                            )
                        ).fetchall()
                    ]
                }
            if op == "checkpoints":
                return {
                    "checkpoints": [
                        {
                            "id": snap.config["configurable"]["checkpoint_id"],
                            "next": snap.next,
                            "status": snap.values.get("status"),
                        }
                        async for snap in graph.aget_state_history(cfg, limit=100)
                    ]
                }
            if op in ("inspect", "fork"):
                if not arg:
                    raise ValueError("checkpoint required")
                snap = await graph.aget_state(config(w["thread_id"], arg))
                if not snap.values:
                    raise ValueError("unknown checkpoint")
                if op == "inspect":
                    return {"state": snap.values, "pending": snap.next}
                # Only search can run in this separate sandbox.
                from recall.agent.graph import Agent

                t = snap.values.get("trip", {})
                if not t.get("mode"):
                    raise ValueError("choose a search checkpoint")
                result = await Agent().turn(user, uid(), t["mode"], seed=t)
                return {"sandbox": result["response"], "calls": result["calls"]}
            snap = await graph.aget_state(cfg)
            old = w["status"]
            if version is not None and version != w["version"]:
                raise ValueError("stale workflow version")
            cp = (
                snap.config["configurable"].get("checkpoint_id")
                if snap.values
                else None
            )
            interrupted = bool(snap.interrupts)
            pending = bool(snap.next) and not interrupted
            data: Any = None
            invoke = False
            if op in ("resume", "recover", "task"):
                if op != "task":
                    if not cp:
                        if old != "CREATED":
                            raise ValueError("missing checkpoint")
                        data = {"route": "search", "text": w["initial_input"]}
                        invoke = True
                    elif pending:
                        invoke = True
                    elif snap.values.get("status") == "RECONCILING" and op == "recover":
                        data = {"route": "reconcile"}
                        invoke = True
            else:
                if old not in ALLOWED.get(op, ()):
                    raise ValueError("invalid workflow transition")
                if pending or cp != w["checkpoint"]:
                    raise ValueError("recover first")
                if op == "edit" and not arg.strip():
                    raise ValueError("request required")
                choice = int(arg) if op in ("select", "modify") else 0
                if op in ("select", "modify") and not 1 <= choice <= len(
                    snap.values["options"]
                ):
                    raise ValueError("invalid selection")
                if interrupted:
                    p = snap.values["approval"]
                    if op in ("approve", "reject") and arg != p["approval_id"]:
                        raise ValueError("stale approval")
                    if w["approval"] != p["approval_id"]:
                        raise ValueError("approval mismatch")
                    data = Command(
                        resume={
                            "decision": op,
                            "approval_id": p["approval_id"],
                            "choice": choice,
                            "text": arg,
                        }
                    )
                elif op in ("approve", "reject", "modify"):
                    raise ValueError("no pending approval")
                else:
                    data = {
                        "route": {"select": "quote", "cancel": "cancel"}.get(
                            op, "search"
                        ),
                        "text": arg,
                        "choice": choice,
                    }
                invoke = True
            if invoke:
                run.hit("before_checkpoint")
                await graph.ainvoke(data, cfg, durability="sync")
                run.hit("after_checkpoint")
                snap = await graph.aget_state(cfg)
            state = snap.values
            cid = snap.config["configurable"].get("checkpoint_id") if state else None
            p = state.get("approval", {})
            status = state.get("status", old)
            stage = snap.next[0] if snap.next else status
            interrupt_id = snap.interrupts[0].id if snap.interrupts else None
            if op != "task" and cid != w["checkpoint"]:
                w = await one(
                    db,
                    """UPDATE workflows SET checkpoint=%s,status=%s,stage=%s,approval=%s,itinerary=%s,version=version+1,updated=now()
     WHERE workflow_id=%s AND owner=%s AND version=%s RETURNING *""",
                    cid,
                    status,
                    stage,
                    p.get("approval_id"),
                    p.get("arguments", {}).get("itinerary")
                    or (None if status in OPEN else w["itinerary"]),
                    wid,
                    user,
                    w["version"],
                )
                if not w:
                    raise ValueError("concurrent modification")
            await run.log(
                checkpoint_id=cid,
                parent_checkpoint_id=(snap.parent_config or {})
                .get("configurable", {})
                .get("checkpoint_id"),
                transition=[old, status],
                interrupt_id=interrupt_id,
                approval_id=p.get("approval_id") or run.w["approval"],
                operation=op,
                steps=run.steps,
                recovered=op == "recover",
            )
            return {
                "workflow_id": wid,
                "request_id": run.request,
                "thread_id": w["thread_id"],
                "version": w["version"],
                "status": status,
                "checkpoint_id": cid,
                "pending": snap.next,
                "interrupt_id": interrupt_id,
                "steps": run.steps,
                "write_ms": saver.writes,
                "read_ms": saver.reads,
                **{
                    k: state[k]
                    for k in ("message", "options", "approval", "reference", "trip")
                    if k in state
                },
            }
