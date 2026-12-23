import asyncio
import json
from collections.abc import Awaitable, Callable, Coroutine
from datetime import UTC, date, datetime
from time import perf_counter
from typing import Any, cast
from uuid import uuid4
from zoneinfo import ZoneInfo

from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import get_runtime

from recall.agent.state import State
from recall.domain.travel import Decision, Trip, merge
from recall.memory.flow import Memory, Session
from recall.providers.mock import Call, Mock, Provider
from recall.timing import mark
from recall.tools.travel import Result, Temporary, registry, retryable, schemas

Update = dict[str, Any]
questions = {
    "mode": "Flight or train?",
    "origin": "Where will you be travelling from?",
    "destination": "Where would you like to go?",
    "travel_date": "What date would you like to travel?",
}


def route(s: State) -> str:
    return str(s["event"]["route"])


def failure(reason: str) -> Update:
    return {
        "error": reason,
        "status": "failed",
        "response": f"Unable to complete request ({reason}). Please try again.",
        "results": [],
        "selected": None,
    }


class Agent:
    def __init__(
        self,
        provider: Provider | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        zone: str = "Asia/Kolkata",
        faults: list[str] | None = None,
        limit: int = 12,
        timeout: float = 0.5,
        memory: Memory | None = None,
    ):
        if not 1 <= limit <= 12 or not 0 < timeout <= 5:
            raise ValueError("invalid bounds")
        self.model = provider or Mock()
        self.clock = clock
        self.zone = ZoneInfo(zone)
        self.tools = registry(list(faults or []))
        self.timeout = timeout
        self.limit = limit
        self.saver = InMemorySaver()
        self.traces: dict[str, list[Update]] = {}
        self.memory = memory
        builder = StateGraph(State, context_schema=Session)
        nodes = {
            "interpret": self.interpret,
            "validate": self.validate,
            "clarify": self.clarify,
            "plan": self.plan,
            "execute": self.execute,
            "review": self.review,
            "respond": self.respond,
        }
        for name, fn in nodes.items():
            builder.add_node(name, RunnableLambda(self.instrument(name, fn)))
            builder.add_conditional_edges(name, route)
        builder.add_edge(START, "interpret")
        self.graph = builder.compile(checkpointer=self.saver)

    def instrument(
        self, name: str, fn: Callable[[State], Awaitable[tuple[Update, str]]]
    ) -> Callable[[State], Coroutine[Any, Any, Update]]:
        async def run(s: State) -> Update:
            start = datetime.now(UTC).isoformat()
            tick = perf_counter()
            try:
                if name == "execute":
                    mark("tool_start")
                u, nxt = await fn(s)
                if name == "execute":
                    mark("tool_end")
            except (ValueError, TypeError, OverflowError):
                u, nxt = failure("invalid input or model output"), END
            steps = s["steps"] + 1
            if steps >= self.limit and nxt != END:
                u.update(failure("step limit"))
                nxt = END
            if nxt == END:
                u["messages"] = ["Agent: " + u["response"]]
            meta = {
                k: u.get(k, s.get(k))
                for k in (
                    "request_id",
                    "thread_id",
                    "tool",
                    "tool_status",
                    "retries",
                    "status",
                    "calls",
                )
            }
            u.update(
                steps=steps,
                event=dict(
                    **meta,
                    node=name,
                    start=start,
                    end=datetime.now(UTC).isoformat(),
                    duration_ms=round((perf_counter() - tick) * 1000, 3),
                    route=nxt,
                ),
            )
            return u

        return run

    async def interpret(self, s: State) -> tuple[Update, str]:
        trip = Trip(**s.get("trip", {}))
        session = get_runtime(Session).context
        if session and session.reply:
            return {
                "response": session.reply,
                "status": "memory",
                "intent": "memory",
            }, END
        text = s["messages"][-1]
        today = date.fromisoformat(s["today"])
        raw = (
            self.model.interpret(text, trip, today)
            if type(self.model) is Mock
            else await asyncio.to_thread(self.model.interpret, text, trip, today)
        )
        d = Decision.model_validate(raw)
        u: Update = {"intent": d.intent, "trip": trip.model_dump()}
        if d.intent in ("general", "ambiguous"):
            u.update(
                response="Specify from or to and the city."
                if d.intent == "ambiguous"
                else "I can search simulated flights and trains.",
                status="clarify" if d.intent == "ambiguous" else "general",
            )
            return u, END
        if d.intent in ("details", "availability"):
            rows = s.get("results", [])
            if d.option > len(rows):
                return u | {
                    "response": "Choose an existing search option.",
                    "status": "clarify",
                }, END
            code = rows[d.option - 1]["itinerary_id"]
            u.update(
                selected=code,
                tool="check_availability"
                if d.intent == "availability"
                else f"get_{trip.mode}_details",
                args={"itinerary_id": code},
            )
            return u, "plan"
        if session:
            for field in s.get("inherited", []):
                setattr(trip, field, None)
        updated = merge(trip, d)
        if session:
            explicit = updated.model_dump()
            updated = self.model.personalize(updated, d, session.context)
            u["inherited"] = [
                k
                for k, v in updated.model_dump().items()
                if v is not None and explicit[k] is None
            ]
        u.update(trip=updated.model_dump(), results=[], selected=None)
        return u, "validate"

    async def validate(self, s: State) -> tuple[Update, str]:
        trip = Trip(**s["trip"])
        missing = trip.missing(date.fromisoformat(s["today"]))
        if missing:
            return {"missing": missing}, "clarify"
        return {
            "missing": [],
            "tool": f"search_{trip.mode}s",
            "args": trip.model_dump(exclude={"mode"}),
        }, "plan"

    async def clarify(self, s: State) -> tuple[Update, str]:
        return {"status": "clarify", "response": questions[s["missing"][0]]}, END

    async def plan(self, s: State) -> tuple[Update, str]:
        raw = (
            self.model.plan(s["tool"], dict(s["args"]))
            if type(self.model) is Mock
            else await asyncio.to_thread(self.model.plan, s["tool"], dict(s["args"]))
        )
        if not isinstance(raw, list) or len(raw) != 1:
            return failure("expected one call"), END
        call = Call.model_validate(raw[0])
        if (
            call.name != s["tool"]
            or schemas[s["tool"]].model_validate(call.args).model_dump() != s["args"]
        ):
            return failure("argument mismatch"), END
        return {"tool_status": "ready"}, "execute"

    async def execute(self, s: State) -> tuple[Update, str]:
        if s["calls"] and (s["calls"] >= 2 or s["tool_status"] != "transient"):
            return failure("duplicate"), END
        msg = AIMessage(
            content="",
            tool_calls=[{"name": s["tool"], "args": s["args"], "id": s["request_id"]}],
        )
        u: Update = {"calls": s["calls"] + 1, "retries": s["calls"]}
        try:
            out = await asyncio.wait_for(
                self.tools.ainvoke({"messages": [msg]}), self.timeout
            )
            result = Result.model_validate_json(out["messages"][0].content)
            rows = [o.model_dump() for o in result.options]
            if s.get("selected"):
                if len(rows) != 1 or rows[0]["itinerary_id"] != s["selected"]:
                    raise ValueError()
                rows = [
                    rows[0] if r["itinerary_id"] == s["selected"] else r
                    for r in s["results"]
                ]
            u.update(results=rows, tool_status="success", error="")
        except (Temporary, TimeoutError, ValueError, TypeError) as exc:
            u.update(
                tool_status="transient" if retryable(exc) else "permanent",
                error=type(exc).__name__,
            )
        return u, "review"

    async def review(self, s: State) -> tuple[Update, str]:
        if s["tool_status"] == "success":
            return {}, "respond"
        if s["tool_status"] == "transient" and s["calls"] < 2:
            return {}, "execute"
        return failure(s["error"]), END

    async def respond(self, s: State) -> tuple[Update, str]:
        rows = [
            r
            for r in s["results"]
            if not s["selected"] or r["itinerary_id"] == s["selected"]
        ]
        body = "; ".join(
            f"{r['itinerary_id']} {r['departure']} INR {r['price_inr']} {'available' if r['available'] else 'unavailable'}"
            for r in rows
        )
        t = s["trip"]
        return {
            "status": "success" if rows else "empty",
            "response": f"Simulated {t['origin']} to {t['destination']} {t['travel_date']}: "
            + (body or "no options"),
        }, END

    @staticmethod
    def key(user: str, thread: str) -> str:
        if not user.strip() or not thread.strip():
            raise ValueError("identity required")
        return json.dumps([user, thread])

    def inspect(self, user: str, thread: str) -> Update:
        return self.graph.get_state(
            {"configurable": {"thread_id": self.key(user, thread)}}
        ).values

    def reset(self, user: str, thread: str) -> None:
        key = self.key(user, thread)
        self.saver.delete_thread(key)
        self.traces.pop(key, None)

    async def turn(
        self,
        user: str,
        thread: str,
        text: str,
        debug: bool = False,
        *,
        seed: Update | None = None,
    ) -> State:
        key = self.key(user, thread)
        if not text.strip() or len(text) > 1000:
            raise ValueError("enter 1–1000 characters")
        now = self.clock()
        if now.tzinfo is None:
            raise ValueError("aware clock required")
        initial: Update = {
            "user_id": user,
            "thread_id": thread,
            "request_id": uuid4().hex,
            "messages": [text],
            "today": now.astimezone(self.zone).date().isoformat(),
            "intent": "",
            "steps": 0,
            "calls": 0,
            "retries": 0,
            "tool": "",
            "tool_status": "idle",
            "args": {},
            "error": "",
            "response": "",
            "status": "running",
        }
        if not self.inspect(user, thread):
            initial.update(
                trip=Trip.model_validate(seed or {}).model_dump(),
                results=[],
                selected=None,
                missing=[],
            )
        session = (
            await self.memory.prepare(
                user,
                thread,
                initial["request_id"],
                now,
                text,
                self.inspect(user, thread),
            )
            if self.memory
            else None
        )
        trace: list[Update] = []
        self.traces[key] = trace
        mark("graph_start")
        async for chunk in self.graph.astream(
            cast(State, initial),
            {"configurable": {"thread_id": key}, "recursion_limit": 14},
            stream_mode="updates",
            context=session,
        ):
            event = next(iter(chunk.values()))["event"]
            trace.append(event)
            if debug:
                print(json.dumps(event))
        mark("graph_end")
        result = self.inspect(user, thread)
        if (
            session
            and result["status"] in ("failed", "clarify")
            and session.context
            and self.memory
        ):
            stage = "failure" if result["status"] == "failed" else "clarify"
            store = self.memory.graph.store
            if store:
                proc = await store.aget(("trusted", "procedures"), stage)
                if proc:
                    session.stage = stage
        if session and result["status"] == "success":
            await asyncio.to_thread(session.save, text, [], result)
        return cast(State, result)
