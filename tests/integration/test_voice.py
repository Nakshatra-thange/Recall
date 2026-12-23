import asyncio
import json
import os
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from recall.durable.service import Service
from recall.durable.storage import Data, uid
from recall.memory.flow import Memory
from recall.memory.repository import RAM, Postgres
from recall.scenarios import complete
from recall.voice.bridge import APPROVE, Bridge, Turn
from recall.voice.model import Remote
from recall.voice.pipeline import Pipeline, Tones, tone
from recall.voice.server import app, participant, resolve


def call(b: Bridge, text: str, conf: float = 1) -> Turn:
    t = asyncio.run(b.final(uid(), text, conf))
    assert t
    b.delivered(t)
    return t


def test_pcm() -> None:
    b = Bridge("u", Memory(RAM()))
    f = Tones(complete)
    p = Pipeline(b, f, f, f, f)
    assert asyncio.run(p.run("silent", [bytes(320)])) is None
    t = asyncio.run(p.run("one", [tone, bytes(320)]))
    assert (
        t
        and p.frames
        and "Simulated" in t.response
        and t.panel["trace"][-1]["node"] == "respond"
    )
    assert {
        "onset",
        "end",
        "partial",
        "final",
        "decision",
        "memory_start",
        "memory_end",
        "context_end",
        "graph_start",
        "graph_end",
        "tool_start",
        "tool_end",
        "response",
        "tts_start",
        "frame",
        "playback_start",
        "playback_end",
    } <= t.times.keys()
    assert not asyncio.run(b.final("one", complete))
    b.close()
    assert not asyncio.run(b.final("two", complete))


def test_fill_and_barge() -> None:
    b = Bridge("u", Memory(RAM()))
    assert "from" in call(b, "flight to Goa").response
    assert "date" in call(b, "Pune").response
    f = Tones("tomorrow")
    p = Pipeline(b, f, f, f, f)
    t = asyncio.run(p.run("three", [tone, bytes(320)], on_frame=p.barge))
    assert t and len(p.frames) == 1 and "playback_end" not in t.times
    assert call(b, "Mumbai instead of Pune").panel["trip"]["origin"] == "Mumbai"
    assert (
        call(b, "change destination to Delhi").panel["trip"]["destination"] == "Delhi"
    )


def test_overlap() -> None:
    async def race() -> None:
        b = Bridge("u", Memory(RAM()))
        entered = asyncio.Event()
        wait = asyncio.Event()
        original = b.agent.execute

        async def delayed(s: Any) -> Any:
            entered.set()
            await wait.wait()
            return await original(s)

        from recall.agent.graph import Agent

        # Rebuild so the compiled node captures the paused read.
        class Slow(Agent):
            async def execute(self, s: Any) -> Any:
                return await delayed(s)

        b.agent = Slow(memory=b.memory)
        old = asyncio.create_task(b.final("one", complete))
        await entered.wait()
        b.interrupt()
        wait.set()
        assert await old is None
        t = await b.final("two", "change destination to Goa")
        assert t and t.panel["trip"]["destination"] == "Goa" and "Goa" in t.response

    asyncio.run(race())


class SlowTones(Tones):
    async def stream(self, pcm: bytes) -> AsyncIterator[tuple[str, bool]]:
        await asyncio.sleep(1)
        yield "x", True

    async def audio(self, text: str) -> AsyncIterator[bytes]:
        await asyncio.sleep(1)
        yield tone


@pytest.mark.parametrize("mode", ["asr", "tts", "empty"])
def test_speech_errors(mode: str) -> None:
    b = Bridge("u", Memory(RAM()))
    f = Tones("" if mode == "empty" else complete)
    slow = SlowTones("")
    p = Pipeline(
        b,
        f,
        f,
        slow if mode == "asr" else f,
        slow if mode == "tts" else f,
        timeout=0.02,
    )
    with pytest.raises(ValueError if mode == "empty" else TimeoutError):
        asyncio.run(p.run("bad", [tone, bytes(320)]))
    assert not p.frames and "Simulated" in call(b, complete).response


@pytest.mark.parametrize("mode", ["timeout", "malformed", "valid"])
def test_remote(monkeypatch: pytest.MonkeyPatch, mode: str) -> None:
    monkeypatch.setenv("RECALL_LLM_URL", "https://mock.invalid")
    monkeypatch.setenv("RECALL_LLM_MODEL", "fixture")
    calls = []

    def serve(req: httpx.Request) -> httpx.Response:
        calls.append(req)
        if mode == "timeout":
            raise httpx.ReadTimeout("late")
        text = (
            json.dumps(
                {"intent": "search", "patch": {"mode": "flight", "destination": "Goa"}}
            )
            if mode == "valid"
            else "unverified 999 INR"
        )
        return httpx.Response(
            200,
            text="data: "
            + json.dumps({"choices": [{"delta": {"content": text}}]})
            + "\n\ndata: [DONE]\n",
        )

    with httpx.Client(transport=httpx.MockTransport(serve)) as client:
        b = Bridge("u", Memory(RAM()), model=Remote(client))
        t = call(b, "flight to Goa")
        assert "999" not in t.response and "llm_start" in t.times
        if mode == "valid":
            assert t.panel["trip"]["destination"] == "Goa" and "llm_token" in t.times
        else:
            assert "Unable" in t.response and len(calls) <= 3


def test_web(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("POSTGRES_PASSWORD", raising=False)
    monkeypatch.setenv("LIVEKIT_API_SECRET", uid())
    room = "recall-" + uid()
    assert resolve(room, participant(room)) == os.getenv("RECALL_DEV_USER", "demo")
    with pytest.raises(PermissionError):
        resolve(room, "display-name")
    with TestClient(app) as c:
        assert c.post("/api/connect", json={}).status_code == 403
        c.headers["Origin"] = "http://localhost:8090"
        session = c.post("/api/connect", json={}).json()["session"]
        data = {"session": session, "turn": "abc", "text": complete}
        assert "Simulated" in c.post("/api/turn", json=data).json()["response"]
        assert not c.post("/api/turn", json=data).json()
        assert c.post("/api/turn", json=data | {"user": "foreign"}).status_code == 422
        c.post("/api/disconnect", json=data)
        assert c.post("/api/turn", json=data).status_code == 403


db = pytest.mark.skipif(not os.getenv("RECALL_DB_TEST"), reason="isolated PostgreSQL")


@db
def test_calls() -> None:
    repo = Postgres(True)
    m = Memory(repo)
    u = uid()
    try:

        def fresh(line: str) -> Turn:
            b = Bridge(u, m)
            t = call(b, line)
            b.close()
            return t

        first = fresh("I usually travel from Pune and prefer evening flights.")
        second = fresh("Find me a flight to Bangalore tomorrow.")
        assert (
            first.panel["session"] != second.panel["session"]
            and len(second.panel["memory"]) == 2
        )
        assert (
            second.panel["trip"]["origin"] == "Pune"
            and second.panel["trip"]["departure"] == "evening"
        )
        assert (
            fresh("This time I need a morning flight.").panel["trip"]["departure"]
            == "morning"
        )

        def facts() -> Data:
            return {
                r.slot: r.content
                for r, _ in repo.read(u, "semantic", datetime.now(UTC))
            }

        assert facts()["departure"] == "evening"
        fresh("From now on, I prefer morning flights.")
        assert facts() == {"origin": "Pune", "departure": "morning"}
        assert "Historical" in fresh("previous Bangalore trip").response
        assert not call(Bridge(uid(), m), "flight to Goa tomorrow").panel["memory"]
    finally:
        repo.pool.close()


class Fault(Service):
    fault = ""

    async def call(
        self, user: str, op: str, wid: str = "", arg: str = "", **kw: Any
    ) -> Data:
        return await super().call(
            user, op, wid, arg, fault=self.fault if op == "approve" else "", **kw
        )


@db
@pytest.mark.parametrize("fault", ["", "changed", "unknown"])
def test_voice_approval(fault: str) -> None:
    m = Memory(RAM())
    s = Fault(m, True)
    asyncio.run(s.setup())
    u = uid()
    b = Bridge(u, m, s)
    assert "Simulated" in call(b, "reserve flight from Pune to Goa tomorrow").response
    offer = call(b, "select first")
    assert offer.proposal
    w = b.active
    b.close()
    assert "No unfinished" in call(Bridge(uid(), m, s), "continue").response
    b = Bridge(u, m, s)
    assert call(b, "continue").proposal == offer.proposal
    for word, confidence in [
        ("yes", 1),
        (APPROVE + "?", 1),
        (APPROVE, 0.45),
        ("okay approve", 1),
    ]:
        call(b, word, confidence)
        assert not asyncio.run(s.call(u, "actions", w))["action"]
    s.fault = fault
    result = call(b, APPROVE)
    if fault == "changed":
        assert result.proposal["approval_id"] != offer.proposal["approval_id"]
        assert not asyncio.run(s.call(u, "actions", w))["action"]
    elif fault == "unknown":
        assert "uncertain" in result.response
        b.interrupt()
        assert asyncio.run(s.call(u, "recover", w))["status"] == "RECONCILING"
        assert asyncio.run(s.call(u, "actions", w))["action"]["attempts"] == 1
    else:
        assert "verified" in result.response


@db
def test_disconnect_during_dispatch(monkeypatch: pytest.MonkeyPatch) -> None:
    from recall.durable.storage import Run

    async def test() -> None:
        original = Run.settle
        reached = asyncio.Event()
        resume = asyncio.Event()

        async def pause(self: Run, a: Data, recovery: bool = False) -> Data:
            reached.set()
            await resume.wait()
            return await original(self, a, recovery)

        monkeypatch.setattr(Run, "settle", pause)
        m = Memory(RAM())
        s = Service(m, True)
        await s.setup()
        u = uid()
        b = Bridge(u, m, s)
        await b.final("a", "reserve train from Pune to Goa tomorrow", 1)
        offer = await b.final("b", "select first", 1)
        assert offer
        b.delivered(offer)
        task = asyncio.create_task(b.final("c", APPROVE, 1))
        await asyncio.wait_for(reached.wait(), 5)
        b.close()
        resume.set()
        assert await task is None
        receipt = (await s.call(u, "actions", b.active))["action"]
        assert receipt["attempts"] == 1 and receipt["reference"].startswith("SIM-")

    asyncio.run(test())


def test_concurrent_voice_and_failure() -> None:
    class Offline(RAM):
        def read(self, *args: Any, **kwargs: Any) -> Any:
            raise OSError()

    async def test() -> None:
        m = Memory(RAM())
        a, b = Bridge(uid(), m), Bridge(uid(), m)
        await a.final("a", "I prefer evening")
        x, y = await asyncio.gather(a.final("b", complete), b.final("b", complete))
        assert (
            x
            and y
            and x.panel["trip"]["departure"] == "evening"
            and not y.panel["memory"]
        )
        result = await Bridge(uid(), Memory(Offline())).final("a", complete)
        assert result and result.panel["warnings"] and "Simulated" in result.response

    asyncio.run(test())


def test_cancel_generation(monkeypatch: pytest.MonkeyPatch) -> None:
    import threading

    entered = threading.Event()
    resume = threading.Event()

    class Model(Remote):
        def __init__(self) -> None:
            pass

        def grounded(self, verified: str) -> str:
            entered.set()
            resume.wait(3)
            return verified

    async def test() -> None:
        b = Bridge(uid(), Memory(RAM()), model=Model())
        task = asyncio.create_task(b.final("t", "thanks"))
        assert await asyncio.to_thread(entered.wait, 2)
        b.interrupt()
        resume.set()
        assert await task is None and b.render and b.render.cancelled()

    from recall.providers.mock import Mock

    monkeypatch.setattr(Model, "interpret", Mock.interpret)
    asyncio.run(test())


@db
def test_model_separation() -> None:
    from recall.memory.embedding import Synthetic
    from recall.memory.reindex import migrate

    class NewEncoder(Synthetic):
        model = "test-hash-v2"

    u = uid()
    repo = Postgres(True)
    try:
        call(Bridge(u, Memory(repo)), complete)
        repo.encoder = NewEncoder()
        now = datetime.now(UTC)
        assert repo.read(u, "episodic", now, query="flight")[0][1] == 0
        assert migrate(repo, u) == 1 and migrate(repo, u) == 0
        assert repo.read(u, "episodic", now, query="flight")[0][1] > 0
    finally:
        repo.pool.close()


def test_livekit_offline_contract(monkeypatch: pytest.MonkeyPatch) -> None:
    from livekit import api
    from livekit.agents import Agent

    from recall.voice.worker import Voice

    assert issubclass(Voice, Agent)
    monkeypatch.delenv("POSTGRES_PASSWORD", raising=False)
    key, secret = uid(), uid() + uid()
    for name, value in {
        "LIVEKIT_API_KEY": key,
        "LIVEKIT_API_SECRET": secret,
        "LIVEKIT_URL": "wss://example.invalid",
        "SARVAM_API_KEY": uid(),
    }.items():
        monkeypatch.setenv(name, value)
    with TestClient(app) as c:
        c.headers["Origin"] = "http://127.0.0.1:8090"
        body = c.post("/api/connect", json={}).json()
        info = c.post("/api/voice", json={"session": body["session"]}).json()
        grant = api.TokenVerifier(key, secret).verify(info["token"])
        assert grant.video and grant.video.room_join and grant.video.room
        assert resolve(grant.video.room, grant.identity) == os.getenv(
            "RECALL_DEV_USER", "demo"
        )
        with pytest.raises(PermissionError):
            resolve(grant.video.room + "x", grant.identity)
        c.post("/api/disconnect", json={"session": body["session"]})
