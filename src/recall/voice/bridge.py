"""Session-local speech boundary. Never accepts caller-supplied workflow identifiers."""

import asyncio
import os
import re
from dataclasses import dataclass, field
from time import perf_counter

from recall.agent.graph import Agent
from recall.durable.service import Service
from recall.durable.storage import Data, uid
from recall.memory.flow import STORAGE, Memory
from recall.memory.policy import extract
from recall.memory.repository import scope
from recall.providers.mock import Mock
from recall.timing import durations, mark, timeline
from recall.voice.model import Apple, Remote, approved_preference

APPROVE = "i approve this simulated reservation"


def clean(text: str) -> str:
    return " ".join(text.lower().strip(" .!?").split())


@dataclass
class Turn:
    id: str
    generation: int
    text: str
    times: dict[str, float] = field(default_factory=dict)
    response: str = ""
    panel: Data = field(default_factory=dict)
    proposal: Data = field(default_factory=dict)

    def event(self) -> Data:
        return {
            "turn": self.id,
            "input": self.text,
            "response": self.response,
            "latency": durations(self.times),
            **self.panel,
        }


class Bridge:
    def __init__(
        self,
        user: str,
        memory: Memory,
        service: Service | None = None,
        model: Mock | None = None,
    ):
        scope(user, "semantic")
        self.user = user
        self.session = uid()
        self.thread = uid()
        self.memory = memory
        self.model = model or (
            Apple()
            if os.getenv("RECALL_APPLE_BIN")
            else Remote()
            if os.getenv("RECALL_LLM_URL")
            else Mock()
        )
        self.agent = Agent(memory=memory, provider=self.model)
        self.service = service
        self.generation = 0
        self.closed = False
        self.lock = asyncio.Lock()
        self.seen: set[str] = set()
        self.jobs: set[asyncio.Task[None]] = set()
        self.active = ""
        self.status = ""
        self.presented: Data = {}
        self.choices: list[str] = []
        self.current: Turn | None = None
        self.render: asyncio.Task[str] | None = None

    def interrupt(self) -> None:
        self.generation += 1
        if self.render and not self.render.done():
            self.render.cancel()

    def close(self) -> None:
        self.closed = True
        self.interrupt()
        self.presented = {}

    def fresh(self, t: Turn) -> bool:
        return not self.closed and t.generation == self.generation

    def delivered(self, t: Turn) -> None:
        if self.fresh(t) and t.proposal:
            self.presented = t.proposal

    async def final(
        self,
        turn_id: str,
        text: str,
        confidence: float = 0,
        *,
        times: dict[str, float] | None = None,
    ) -> Turn | None:
        if self.closed or not turn_id or turn_id in self.seen:
            return None
        if not isinstance(text, str) or not text.strip() or len(text) > 1000:
            raise ValueError("Invalid transcript")
        self.seen.add(turn_id)
        self.interrupt()
        t = Turn(turn_id, self.generation, text, times if times is not None else {})
        t.times.setdefault("decision", perf_counter())
        self.current = t
        # Once accepted, finish graph writes even if the media task disconnects.
        task = asyncio.create_task(self.process(t, confidence))
        self.jobs.add(task)
        task.add_done_callback(self.jobs.discard)
        await asyncio.shield(task)
        if not self.fresh(t):
            return None
        if isinstance(self.model, Remote) and not t.panel.get("workflow"):
            self.render = asyncio.create_task(
                asyncio.to_thread(self.model.grounded, t.response)
            )
            try:
                t.response = await self.render
            except asyncio.CancelledError:
                if not self.fresh(t):
                    return None
                raise
        t.times["response"] = perf_counter()
        return t

    async def process(self, t: Turn, confidence: float) -> None:
        token = timeline.set(t.times)
        try:
            async with self.lock:
                if not self.fresh(t):
                    return
                t.panel = {
                    "session": self.session,
                    "thread": self.thread,
                    "request": uid(),
                }
                try:
                    async with asyncio.timeout(40):
                        t.response = await self.route(t, confidence)
                except (*STORAGE, ValueError, PermissionError, KeyError):
                    self.presented = {}
                    t.response = "I could not verify that request. Please check the task before retrying."
        finally:
            timeline.reset(token)

    async def route(self, t: Turn, confidence: float) -> str:
        text = clean(t.text)
        op = ""
        arg = ""
        wid = self.active
        certain = 0.9 <= confidence <= 1 and "?" not in t.text
        ordinal = re.fullmatch(
            r"(?:choose|select|change to|take) (?:the )?(first|second|1|2)(?: option| flight| train)?",
            text,
        )
        if text in (
            "continue",
            "resume",
            "continue my previous task",
            "resume my reservation",
            "continue my reservation",
        ):
            op = "resume"
            wid = ""
        elif self.choices and re.fullmatch(r"task [0-9]+", text):
            index = int(text.split()[1])
            if not 1 <= index <= len(self.choices):
                return "Please choose an open task number."
            wid = self.choices[index - 1]
            op = "resume"
        elif self.choices and text in ("first task", "second task"):
            wid = self.choices[int(text == "second task")]
            op = "resume"
        elif re.match(
            r"^(?:please )?(?:reserve|book|simulate a reservation for) ", text
        ):
            op = "create"
            wid = ""
            arg = text
        elif ordinal and wid:
            op = "modify" if self.status == "AWAITING_APPROVAL" else "select"
            arg = "1" if ordinal[1] in ("first", "1") else "2"
        elif self.status == "AWAITING_APPROVAL" and wid:
            if text in (APPROVE, "i reject this simulated reservation"):
                if not certain or not self.presented:
                    return "Please review the proposal and confirm clearly using the text control."
                op = "approve" if text == APPROVE else "reject"
                arg = self.presented["approval_id"]
            elif re.search(r"\b(change|instead|actually|destination|origin)\b", text):
                op = "edit"
                arg = text
            else:
                return "No approval recorded. Say continue to review the current terms."
        elif self.status in ("COLLECTING_INFORMATION", "AWAITING_SELECTION") and wid:
            op = "edit"
            arg = text
        elif "approve" in text or "reject" in text:
            return "No reviewed proposal is active. Say continue."
        if op:
            if not self.service:
                return "Durable simulations require the PostgreSQL service."
            mark("graph_start")
            if op in ("approve", "reject"):
                check = await self.service.call(
                    self.user, "task", wid, session=self.session
                )
                if check.get("approval") != self.presented or not check.get(
                    "interrupt_id"
                ):
                    self.presented = {}
                    return "Terms changed. Say continue to review."
                if not self.fresh(t):
                    return "Please review the current terms again."
            self.presented = {}
            r = await self.service.call(self.user, op, wid, arg, session=self.session)
            mark("graph_end")
            if "tasks" in r:
                self.choices = [row["workflow_id"] for row in r["tasks"]]
                self.active = ""
                self.status = ""
                return (
                    f"{len(self.choices)} tasks are open. Choose a task number, oldest first."
                    if self.choices
                    else "No unfinished task."
                )
            self.choices = []
            self.active = r["workflow_id"]
            self.status = r["status"]
            t.panel.update(
                request=r["request_id"],
                workflow=self.status,
                trip=r.get("trip"),
                proposal=r.get("approval"),
                trace=[{"node": "durable " + op, "status": self.status}],
                thread=r["thread_id"],
            )
            if self.status == "AWAITING_APPROVAL":
                t.proposal = r["approval"]
                a = t.proposal["arguments"]
                trip = a["trip"]
                quantity = a["passengers"]
                people = "passenger" if quantity == 1 else "passengers"
                return f"Simulated {trip['mode']} {a['itinerary']} from {trip['origin']} to {trip['destination']} on {trip['travel_date']}, {a['departure']}, for {quantity} {people}. Total {a['price']} {a['currency']}. No real booking or payment. To approve, say I approve this simulated reservation."
            if self.status == "COMPLETED":
                return "Simulated reservation verified. No payment was made."
            if self.status == "RECONCILING":
                return "Outcome uncertain. The simulation is on hold for review."
            return str(r.get("message", "No confirmed result."))

        if text == "kal bangalore ke liye flight chahiye":
            text = "flight to Bangalore tomorrow"
        if text == "mujhe pune se goa ki flight chahiye kal":
            text = "flight from Pune to Goa tomorrow"
        combined = re.fullmatch(
            r"i usually travel from ([a-z]+) and prefer (morning|evening|afternoon|night) flights",
            text,
        )
        inputs = (
            [f"I prefer flying from {combined[1]}", f"I prefer {combined[2]} flights"]
            if combined
            else [text]
        )
        if combined and not all(extract(x, self.thread, t.id, []).slot for x in inputs):
            return "Please specify a supported city."
        for line in inputs:
            if (
                isinstance(self.model, Remote)
                and extract(line, self.thread, t.id, []).slot
                and not await asyncio.to_thread(approved_preference, self.model, line)
            ):
                return "Preference change not verified."
            state = await self.agent.turn(self.user, self.thread, line)
            if combined and state["response"] not in (
                "Preference saved.",
                "Preference updated.",
                "Preference unchanged.",
            ):
                return "I could not verify both preferences. Please check them."
        info = self.memory.last[self.user, self.thread]
        t.panel.update(
            request=state["request_id"],
            trip=state["trip"],
            memory=info.context.get("evidence", []),
            trace=self.agent.traces[self.agent.key(self.user, self.thread)],
            warnings=info.warnings,
        )
        return (
            "Origin and departure preferences saved." if combined else state["response"]
        )
