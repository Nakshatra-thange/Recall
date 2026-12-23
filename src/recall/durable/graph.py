import asyncio
import contextvars
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from time import perf_counter
from typing import Any, TypedDict
from zoneinfo import ZoneInfo

from langchain_core.runnables import RunnableLambda
from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy, interrupt

from recall.agent.graph import Agent
from recall.durable.storage import Data, Run, Saver, digest, one, uid
from recall.memory.flow import Memory


class Task(TypedDict, total=False):
    text: str
    trip: Data
    options: list[Data]
    choice: int
    approval: Data
    decision: str
    status: str
    message: str
    reference: str | None
    route: str


def valid(p: Data) -> bool:
    return datetime.now(UTC) < datetime.fromisoformat(p["expires"])


def build(run: Run, saver: Saver, memory: Memory) -> Any:
    async def search(s: Task) -> Data:
        result = await asyncio.create_task(
            Agent(memory=memory).turn(
                run.w["owner"], run.w["thread_id"], s["text"], seed=s.get("trip")
            ),
            context=contextvars.Context(),
        )
        options = result["results"]
        status = "AWAITING_SELECTION" if options else "COLLECTING_INFORMATION"
        return {
            "trip": result["trip"],
            "options": options,
            "status": status,
            "message": result["response"],
            "approval": {},
            "choice": 0,
            "route": END,
        }

    async def inventory(s: Task) -> Data:
        n = s["choice"]
        if not 1 <= n <= len(s["options"]):
            raise ValueError("invalid itinerary")
        row = s["options"][n - 1]
        offer = digest([run.w["workflow_id"], s["trip"], row["itinerary_id"]])
        await run.db.execute(
            "INSERT INTO simulated_inventory VALUES(%s,%s,%s) ON CONFLICT DO NOTHING",
            (offer, row["price_inr"], row["available"]),
        )
        if run.fault == "changed":
            await run.db.execute(
                "UPDATE simulated_inventory SET price=%s WHERE offer=%s",
                (row["price_inr"] + 500, offer),
            )
        if run.fault == "unavailable":
            await run.db.execute(
                "UPDATE simulated_inventory SET available=false WHERE offer=%s",
                (offer,),
            )
        current = await one(
            run.db,
            "SELECT price,available FROM simulated_inventory WHERE offer=%s",
            offer,
        )
        qty = s["trip"].get("passengers") or 1
        return {
            "itinerary": row["itinerary_id"],
            "trip": s["trip"],
            "departure": row["departure"],
            "passengers": qty,
            "currency": "INR",
            "price": current["price"] * qty,
            "available": current["available"]
            and s["trip"]["travel_date"]
            >= datetime.now(UTC)
            .astimezone(ZoneInfo("Asia/Kolkata"))
            .date()
            .isoformat(),
        }

    async def quote(s: Task) -> Data:
        if run.fault == "quote_timeout" and run.steps == 1:
            raise TimeoutError()
        args = await inventory(s)
        if not args["available"]:
            return {
                "status": "FAILED",
                "message": "Simulation unavailable",
                "approval": {},
                "route": END,
            }
        p = {
            "workflow_id": run.w["workflow_id"],
            "approval_id": uid(),
            "operation": "SIMULATE_RESERVATION",
            "arguments": args,
            "expires": (
                datetime.now(UTC)
                + timedelta(seconds=0 if run.fault == "expired" else 300)
            ).isoformat(),
        }
        p["fingerprint"] = digest(p)
        options = [dict(option) for option in s["options"]]
        options[s["choice"] - 1]["price_inr"] = args["price"] // args["passengers"]
        return {
            "approval": p,
            "options": options,
            "status": "AWAITING_APPROVAL",
            "message": "Review exact simulated reservation",
            "route": "approval",
        }

    async def approval(s: Task) -> Data:
        p = s["approval"]
        answer = interrupt(p)
        if answer["approval_id"] != p["approval_id"]:
            raise ValueError("stale approval")
        match answer["decision"]:
            case "reject" | "cancel":
                return {
                    "status": "CANCELLED",
                    "approval": {},
                    "message": "Proposal cancelled",
                    "route": END,
                }
            case "modify":
                return {"approval": {}, "choice": answer["choice"], "route": "quote"}
            case "edit":
                return {"approval": {}, "text": answer["text"], "route": "search"}
            case "approve":
                if not valid(p):
                    return {
                        "status": "EXPIRED",
                        "message": "Approval expired",
                        "approval": {},
                        "route": END,
                    }
                return {
                    "status": "EXECUTING",
                    "decision": p["approval_id"],
                    "route": "execute",
                }
            case _:
                raise ValueError("invalid decision")

    async def execute(s: Task) -> Data:
        p = s["approval"]
        if (
            p["workflow_id"] != run.w["workflow_id"]
            or s["decision"] != p["approval_id"]
            or p["fingerprint"]
            != digest({k: v for k, v in p.items() if k != "fingerprint"})
        ):
            raise PermissionError()
        prior = await run.action()
        if not prior or prior["status"] == "READY":
            changed = await inventory(s) != p["arguments"]
            if changed or not valid(p):
                if prior:
                    await run.db.execute(
                        "UPDATE actions SET status='FAILED',outcome='invalidated before dispatch',updated=now() WHERE action_id=%s",
                        (prior["action_id"],),
                    )
                    return {
                        "status": "FAILED",
                        "approval": {},
                        "message": "Reserved intent invalidated",
                        "route": END,
                    }
                if changed:
                    return {"route": "quote"}
                return {
                    "status": "EXPIRED",
                    "message": "Approval expired",
                    "approval": {},
                    "route": END,
                }
        return (await run.dispatch(p)) | {"route": END}

    async def reconcile(s: Task) -> Data:
        return (await run.settle(await run.action(), True)) | {"route": END}

    async def cancel(s: Task) -> Data:
        return {
            "status": "CANCELLED",
            "message": "Cancelled",
            "approval": {},
            "route": END,
        }

    def timed(
        name: str, fn: Callable[[Task], Awaitable[Data]]
    ) -> Callable[[Task], Awaitable[Data]]:
        async def node(s: Task) -> Data:
            run.steps += 1
            await run.log(started=name)
            start = perf_counter()
            try:
                return await fn(s)
            finally:
                await run.log(
                    node=name, duration_ms=round((perf_counter() - start) * 1000, 3)
                )

        return node

    def route(s: Task) -> str:
        return s["route"]

    g = StateGraph(Task)
    g.add_conditional_edges(START, route)
    for name, fn in {
        "search": search,
        "quote": quote,
        "approval": approval,
        "execute": execute,
        "cancel": cancel,
        "reconcile": reconcile,
    }.items():
        g.add_node(
            name,
            RunnableLambda(timed(name, fn)),
            retry_policy=RetryPolicy(max_attempts=2, retry_on=TimeoutError)
            if name == "quote"
            else None,
        )
        g.add_conditional_edges(name, route)
    return g.compile(checkpointer=saver)
