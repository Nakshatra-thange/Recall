import asyncio
import operator
import re
from dataclasses import dataclass, field
from datetime import datetime
from time import perf_counter
from typing import Annotated, Any, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langgraph.store.memory import InMemoryStore
from psycopg import Error
from psycopg_pool import PoolTimeout

from recall.memory.policy import assemble, extract, rank, record, values
from recall.memory.repository import Record, Repository
from recall.timing import mark

STORAGE = (Error, PoolTimeout, OSError, TimeoutError)
PROCEDURES = {
    "flight": (
        ["origin", "destination", "travel_date"],
        ["search_flights"],
        "validate date and route",
        "clarify",
    ),
    "train": (
        ["origin", "destination", "travel_date"],
        ["search_trains"],
        "validate date and route",
        "clarify",
    ),
    "clarify": (["missing field"], [], "ask one question", "await input"),
    "selection": (
        ["existing option"],
        ["get_flight_details", "get_train_details", "check_availability"],
        "validate option ID",
        "request selection",
    ),
    "correction": (
        ["target field"],
        ["search_flights", "search_trains"],
        "invalidate stale results",
        "ask if ambiguous",
    ),
    "failure": (["tool status"], [], "retry transient only", "stop after two attempts"),
}


@dataclass
class Session:
    user: str
    thread: str
    source: str
    now: datetime
    repo: Repository
    context: dict[str, Any] = field(default_factory=dict)
    reply: str = ""
    operation: str = "NOOP"
    read_ms: float = 0
    write_ms: float = 0
    warnings: list[str] = field(default_factory=list)
    stage: str = "clarify"
    retrieved: list[str] = field(default_factory=list)

    def save(
        self, message: str, rows: list[Record], state: dict[str, Any] | None = None
    ) -> None:
        candidate = extract(message, self.thread, self.source, rows, state)
        if not candidate.slot:
            return
        start = perf_counter()
        try:
            if candidate.op != "NOOP":
                self.operation = self.repo.write(
                    self.user, record(self.user, candidate, self.now)
                )
            if not state:
                self.reply = {
                    "DELETE": "Preference removed.",
                    "NOOP": "Preference unchanged.",
                    "ADD": "Preference saved.",
                    "UPDATE": "Preference updated.",
                }[self.operation]
        except STORAGE:
            self.warnings.append("write unavailable")
            if not state:
                self.reply = "Memory unavailable. No change confirmed."
        finally:
            self.write_ms += (perf_counter() - start) * 1000


class Input(TypedDict):
    message: str
    prior: dict[str, Any]
    rows: Annotated[list[Record], operator.add]


class Memory:
    def __init__(self, repo: Repository, budget: int = 4096, k: int = 3):
        self.repo = repo
        self.budget = budget
        self.k = k
        self.last: dict[tuple[str, str], Session] = {}
        store = InMemoryStore()
        for name, (required, tools, check, recovery) in PROCEDURES.items():
            store.put(
                ("trusted", "procedures"),
                name,
                {
                    "version": 1,
                    "intent": name,
                    "required": required,
                    "allowed": tools,
                    "validation": check,
                    "recovery": recovery,
                    "constraint": "simulation only",
                },
            )
        g = StateGraph(Input, context_schema=Session)
        g.add_node("semantic", semantic)
        g.add_node("episodic", self.episodic)
        g.add_node("assemble", self.finish)
        for name in ("semantic", "episodic"):
            g.add_edge(START, name)
        g.add_edge(["semantic", "episodic"], "assemble")
        g.add_edge("assemble", END)
        self.graph = g.compile(store=store)

    async def prepare(
        self,
        user: str,
        thread: str,
        source: str,
        now: datetime,
        msg: str,
        prior: dict[str, Any],
    ) -> Session:
        s = Session(user, thread, source, now, self.repo)
        self.last[user, thread] = s
        t = msg.lower()
        if t.strip(" .!") in ("thanks", "thank you", "hi", "hello"):
            return s
        s.stage = (
            "selection"
            if re.search("details|availability|option|first|second", t)
            else "correction"
            if re.search("instead|change|actually", t)
            else "train"
            if "train" in t
            else "flight"
            if "flight" in t
            else prior.get("trip", {}).get("mode") or "clarify"
        )
        start = perf_counter()
        mark("memory_start")
        await self.graph.ainvoke(
            {"message": msg, "prior": prior, "rows": []}, context=s
        )
        s.read_ms = (perf_counter() - start) * 1000 - s.write_ms
        return s

    async def episodic(self, state: Input, runtime: Runtime[Session]) -> dict[str, Any]:
        s = runtime.context
        if not re.search("previous|similar|last trip", state["message"].lower()):
            return {"rows": []}
        try:
            return {
                "rows": [
                    r
                    for r, _ in await asyncio.to_thread(
                        rank, s.repo, s.user, state["message"], s.now, self.k
                    )
                ]
            }
        except STORAGE:
            s.warnings.append("episodes unavailable")
            return {"rows": []}

    async def finish(self, state: Input, runtime: Runtime[Session]) -> dict[str, Any]:
        s = runtime.context
        assert runtime.store
        proc = await runtime.store.aget(("trusted", "procedures"), s.stage)
        assert proc
        rows = sorted(state["rows"], key=lambda r: r.kind != "semantic")
        msg = state["message"]
        prior = state["prior"]
        try:
            task = {
                k: v
                for k, v in prior.get("trip", {}).items()
                if k not in prior.get("inherited", [])
            }
            recent = [x for x in prior.get("messages", []) if "prefer" not in x.lower()]
            mark("memory_end")
            mark("context_start")
            s.context = assemble(msg, task, proc.value, rows, recent, self.budget)
            mark("context_end")
            s.retrieved = [r["id"] for r in s.context["evidence"]]
            await asyncio.to_thread(s.save, msg, rows)
            if s.operation in ("DELETE", "UPDATE"):
                for (owner, _), previous in list(self.last.items()):
                    if owner == s.user and previous is not s:
                        previous.context.clear()
                s.context["evidence"] = []
                s.context["recent"] = []
        except ValueError as exc:
            s.reply = str(exc)
        if re.search("previous|similar|last trip", msg.lower()) and not s.reply:
            episode = next(
                (r for r in s.context["evidence"] if r["kind"] == "episodic"), None
            )
            safe = r"(?:searched|selected|inspected) (?:flight|train) from [A-Za-z]+ to [A-Za-z]+ on \d{4}-\d\d-\d\d"
            s.reply = (
                "Historical simulation: "
                + episode["content"]
                + ". Supply a new date for live-task simulation."
                if episode and re.fullmatch(safe, episode["content"])
                else "No matching verified trip."
            )
        return {}


def semantic(state: Input, runtime: Runtime[Session]) -> dict[str, Any]:
    s = runtime.context
    try:
        c = extract(state["message"], s.thread, s.source, [])
    except ValueError:
        return {"rows": []}
    keys = (
        [c.slot]
        if c.slot
        else ["origin", "mode", "budget", "departure", "airline", "seat"]
    )
    if s.stage == "selection" and not c.slot:
        return {"rows": []}
    try:
        return {"rows": [r for r, _ in s.repo.read(s.user, "semantic", s.now, keys)]}
    except STORAGE:
        s.warnings.append("preferences unavailable")
        return {"rows": []}


def defaults(s: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    if s:
        for item in s.get("evidence", []):
            k, v = item["slot"], item["content"]
            if item["kind"] != "semantic":
                continue
            if k in ("mode", "origin", "departure") and v in values[k]:
                result[k] = v
            if k == "budget" and re.fullmatch("[1-9]\\d{0,7}", v):
                result[k] = int(v)
    return result
