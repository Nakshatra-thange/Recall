import asyncio
import os
import subprocess
import sys
from typing import Any

import pytest

from recall.durable.service import Service
from recall.durable.storage import Data, connect, one, uid
from recall.memory.flow import Memory
from recall.memory.repository import RAM, Postgres

pytestmark = pytest.mark.skipif(
    not os.getenv("RECALL_DB_TEST"), reason="requires isolated pgvector service"
)
request_text = "flight from Pune to Goa tomorrow"


def service() -> Service:
    return Service(Memory(RAM()), True)


def call(s: Service, u: str, op: str, w: str = "", arg: str = "", **kw: Any) -> Data:
    return asyncio.run(s.call(u, op, w, arg, **kw))


@pytest.fixture(scope="module", autouse=True)
def setup() -> None:
    asyncio.run(service().setup())


def proposal(s: Service, u: str, fault: str = "") -> tuple[str, str]:
    r = call(s, u, "create", arg=request_text)
    assert r["checkpoint_id"] and r["status"] == "AWAITING_SELECTION"
    wid = r["workflow_id"]
    p = call(s, u, "select", wid, "1", fault=fault)
    assert p["interrupt_id"] and p["approval"]["arguments"]["price"] == 3100
    return wid, p["approval"]["approval_id"]


async def effects(w: str) -> int:
    async with await connect(True) as db:
        row = await one(
            db,
            "SELECT count(*) n FROM actions JOIN simulated_receipts USING(key) WHERE workflow_id=%s",
            w,
        )
        return int(row["n"])


def test_identity() -> None:
    s = service()
    u = uid()
    r = call(s, u, "create", arg="flight to Goa")
    w = r["workflow_id"]
    assert r["status"] == "COLLECTING_INFORMATION"
    r2 = call(s, u, "edit", w, "from Pune tomorrow", version=r["version"])
    assert r2["trip"]["destination"] == "Goa" and r2["options"]
    with pytest.raises(ValueError):
        call(s, u, "edit", w, "from Mumbai", version=r["version"])
    assert call(service(), u, "resume")["workflow_id"] == w
    other, p = proposal(s, u)
    assert len(call(s, u, "resume")["tasks"]) == 2
    assert call(s, u, "task", other)["thread_id"] != r["thread_id"]
    for op in (
        "resume",
        "approve",
        "task",
        "actions",
        "events",
        "checkpoints",
        "cancel",
    ):
        with pytest.raises(PermissionError):
            call(s, uid(), op, other, p)
    assert not asyncio.run(effects(other))
    call(s, u, "cancel", w)
    with pytest.raises(ValueError):
        call(s, u, "select", w, "1")


@pytest.mark.parametrize(
    "decision,status",
    [("reject", "CANCELLED"), ("cancel", "CANCELLED"), ("expired", "EXPIRED")],
)
def test_denied(decision: str, status: str) -> None:
    s = service()
    u = uid()
    w, p = proposal(s, u, decision)
    assert (
        call(s, u, "approve" if decision == "expired" else decision, w, p)["status"]
        == status
    )
    with pytest.raises(ValueError):
        call(s, u, "approve", w, p)
    assert not asyncio.run(effects(w))


def test_modify() -> None:
    s = service()
    u = uid()
    w, p = proposal(s, u)
    updated = call(s, u, "modify", w, "2")["approval"]
    assert updated["arguments"]["itinerary"] == "F2"
    with pytest.raises(ValueError):
        call(s, u, "approve", w, p)
    assert call(s, u, "approve", w, updated["approval_id"])["reference"].startswith(
        "SIM-"
    )
    with pytest.raises(ValueError):
        call(s, u, "approve", w, p)
    assert asyncio.run(effects(w)) == 1


@pytest.mark.parametrize(
    "fault,status",
    [
        ("transient", "COMPLETED"),
        ("timeout_after", "COMPLETED"),
        ("timeout_before", "COMPLETED"),
        ("permanent", "FAILED"),
        ("unknown", "RECONCILING"),
        ("changed", "AWAITING_APPROVAL"),
        ("unavailable", "FAILED"),
    ],
)
def test_provider(fault: str, status: str) -> None:
    s = service()
    u = uid()
    w, p = proposal(s, u)
    r = call(s, u, "approve", w, p, fault=fault)
    assert r["status"] == status
    assert asyncio.run(effects(w)) == int(status == "COMPLETED")
    if fault == "changed":
        assert r["approval"]["arguments"]["price"] == 3600
        with pytest.raises(ValueError):
            call(s, u, "approve", w, p)
        assert (
            call(s, u, "approve", w, r["approval"]["approval_id"])["status"]
            == "COMPLETED"
        )
    if fault == "unknown":
        assert call(s, u, "recover", w)["status"] == "RECONCILING"
        assert call(s, u, "actions", w)["action"]["attempts"] == 1
    if fault in ("timeout_before", "transient"):
        assert call(s, u, "actions", w)["action"]["attempts"] == 2


def worker(u: str, point: str, w: str, arg: str) -> None:
    proc = subprocess.run(
        [sys.executable, "-m", "recall.durable.worker", u, point, w, arg],
        env=os.environ | {"PYTHONPATH": "src"},
        timeout=30,
        check=False,
    )
    assert proc.returncode == (0 if point == "interrupt" else 73)


@pytest.mark.parametrize(
    "point",
    [
        "before_checkpoint",
        "after_checkpoint",
        "before_ledger",
        "after_ledger",
        "before_provider",
        "after_provider",
        "after_success",
    ],
)
def test_crash(point: str) -> None:
    u = uid()
    s = service()
    if "checkpoint" in point:
        worker(u, point, "", request_text)
        r = call(s, u, "resume")
        assert r["status"] == "AWAITING_SELECTION" and r["options"]
        assert not asyncio.run(effects(r["workflow_id"]))
    else:
        w, p = proposal(s, u)
        worker(u, point, w, p)
        result = call(service(), u, "recover", w)
        assert result["status"] == "COMPLETED" and result["reference"].startswith(
            "SIM-"
        )
        assert call(s, u, "actions", w)["action"]["attempts"] == 1
        assert asyncio.run(effects(w)) == 1


def test_process_and_history() -> None:
    u = uid()
    s = service()
    w = call(s, u, "create", arg=request_text)["workflow_id"]
    worker(u, "interrupt", w, "")
    r = call(service(), u, "resume", w)
    assert r["interrupt_id"]
    history = call(s, u, "checkpoints", w)["checkpoints"]
    assert len(history) >= 4
    cp = history[0]["id"]
    assert call(s, u, "inspect", w, cp)["pending"]
    assert call(s, u, "fork", w, cp)["calls"] == 1
    assert not asyncio.run(effects(w))
    assert (
        call(s, u, "approve", w, r["approval"]["approval_id"])["status"] == "COMPLETED"
    )
    assert asyncio.run(effects(w)) == 1


@pytest.mark.parametrize("other", ["approve", "cancel", "resume"])
def test_race(other: str) -> None:
    s = service()
    u = uid()
    w, p = proposal(s, u)

    async def race() -> None:
        results = await asyncio.gather(
            s.call(u, "approve", w, p),
            service().call(u, other, w, p),
            return_exceptions=True,
        )
        assert all(isinstance(x, (dict, ValueError)) for x in results)

    asyncio.run(race())
    status = call(s, u, "task", w)["status"]
    assert status in ("CANCELLED", "COMPLETED")
    assert asyncio.run(effects(w)) == int(status == "COMPLETED")


def test_memory_continuity() -> None:
    repo = Postgres(True)
    try:
        s = Service(Memory(repo), True)
        u = uid()
        from recall.agent.graph import Agent

        asyncio.run(
            Agent(memory=s.memory).turn(u, "before", "I prefer evening flights")
        )
        assert call(s, u, "create", arg=request_text)["trip"]["departure"] == "evening"
    finally:
        repo.pool.close()


def test_delayed_receipt() -> None:
    s = service()
    u = uid()
    w, p = proposal(s, u)
    assert call(s, u, "approve", w, p, fault="unknown")["status"] == "RECONCILING"

    async def late() -> None:
        async with await connect(True) as db:
            await db.execute(
                "INSERT INTO simulated_receipts SELECT key,fingerprint,'SIM-late-' || workflow_id,now() FROM actions WHERE workflow_id=%s",
                (w,),
            )

    asyncio.run(late())
    assert call(s, u, "recover", w)["reference"] == "SIM-late-" + w
    assert call(s, u, "actions", w)["action"]["attempts"] == 1


def test_read_retry() -> None:
    s = service()
    u = uid()
    w, _ = proposal(s, u, "quote_timeout")
    assert (
        len([e for e in call(s, u, "events", w)["events"] if e.get("node") == "quote"])
        == 2
    )


def test_concurrent_edit_and_resume() -> None:
    s = service()
    u = uid()
    r = call(s, u, "create", arg=request_text)
    w = r["workflow_id"]

    async def edits() -> None:
        results = await asyncio.gather(
            *(
                service().call(u, "edit", w, line, version=r["version"])
                for line in ("from Mumbai", "from Delhi")
            ),
            return_exceptions=True,
        )
        assert sum(isinstance(x, ValueError) for x in results) == 1
        states = await asyncio.gather(
            *(service().call(u, "resume", w) for _ in range(2))
        )
        assert states[0]["checkpoint_id"] == states[1]["checkpoint_id"]

    asyncio.run(edits())


def test_independent_approvals_and_fingerprints() -> None:
    s = service()
    u = uid()
    left, first = proposal(s, u)
    right, second = proposal(s, u)
    with pytest.raises(ValueError):
        call(s, u, "approve", left, second)
    assert not asyncio.run(effects(left))

    async def both() -> None:
        results = await asyncio.gather(
            s.call(u, "approve", left, first),
            service().call(u, "approve", right, second),
        )
        assert all(r["status"] == "COMPLETED" for r in results)
        assert results[0]["reference"] != results[1]["reference"]

    asyncio.run(both())
    assert asyncio.run(effects(left)) == asyncio.run(effects(right)) == 1
