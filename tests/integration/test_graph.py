import asyncio
from typing import Any

import pytest

from recall.agent.graph import Agent
from recall.agent.state import State
from recall.providers.mock import Mock
from recall.scenarios import Loop, clock, complete, correction, evaluate


def turn(a: Agent, line: str = complete, t: str = "main", user: str = "u") -> State:
    s = asyncio.run(a.turn(user, t, line))
    trace = a.traces[a.key(user, t)]
    assert len(trace) == s["steps"] <= 12
    assert trace[-1]["route"] == "__end__"
    assert [e["route"] for e in trace[:-1]] == [e["node"] for e in trace[1:]]
    assert sum(e["node"] == "execute" for e in trace) == s["calls"] <= 2
    return s


def test_complete() -> None:
    a = Agent(clock=clock)
    s = turn(a)
    assert s["calls"] == 1 and s["tool"] == "search_flights" and len(s["results"]) == 2
    assert [e["node"] for e in a.traces[a.key("u", "main")]] == [
        "interpret",
        "validate",
        "plan",
        "execute",
        "review",
        "respond",
    ]


def test_filling() -> None:
    a = Agent(clock=clock)
    assert turn(a, "flight to Bangalore")["missing"] == ["origin", "travel_date"]
    assert turn(a, "Pune")["calls"] == 0
    assert turn(a, "tomorrow")["args"]["travel_date"] == "2026-12-25"


@pytest.mark.parametrize(
    "line,key,value",
    [
        (correction, "origin", "Mumbai"),
        ("change destination to Goa", "destination", "Goa"),
        ("change budget to 3150", "budget", 3150),
        ("evening", "departure", "evening"),
        ("train", "mode", "train"),
        ("2 passengers", "passengers", 2),
    ],
)
def test_changes(line: str, key: str, value: object) -> None:
    a = Agent(clock=clock)
    old = turn(a, complete + " budget 5000")
    s = turn(a, line)
    assert s["trip"] == old["trip"] | {key: value}
    assert s["calls"] == 1 and s["tool"] == (
        "search_trains" if key == "mode" else "search_flights"
    )
    if key == "budget":
        assert len(s["results"]) == 1


def test_ambiguous() -> None:
    a = Agent(clock=clock)
    old = turn(a)
    for line in ["actually make it Mumbai", "Goa instead of Delhi", "hello"]:
        s = turn(a, line)
        assert s["trip"] == old["trip"] and not s["calls"]
        assert s["status"] == ("general" if line == "hello" else "clarify")


@pytest.mark.parametrize("mode", ["train", "flight"])
def test_followup(mode: str) -> None:
    a = Agent(clock=clock, faults=["", "changed", "unavailable"])
    old = turn(a, complete.replace("flight", mode))
    s = turn(a, "details second")
    assert (
        s["tool"] == f"get_{mode}_details"
        and s["results"][1]["price_inr"] == old["results"][1]["price_inr"] + 500
    )
    s = turn(a, "availability second")
    assert s["tool"] == "check_availability" and "unavailable" in s["response"]


@pytest.mark.parametrize(
    "faults,status,calls",
    [
        (["empty"], "empty", 1),
        (["temporary"], "success", 2),
        (["permanent"], "failed", 1),
        (["temporary"] * 2, "failed", 2),
        (["timeout"] * 2, "failed", 2),
        (["malformed"], "failed", 1),
    ],
)
def test_failures(faults: list[str], status: str, calls: int) -> None:
    s = turn(Agent(clock=clock, faults=faults, timeout=0.1))
    assert (s["status"], s["calls"], s["retries"]) == (status, calls, calls - 1)
    assert bool(s["results"]) == (status == "success")
    assert ("INR" in s["response"]) == (status == "success")


class BadArgs(Mock):
    def plan(self, name: str, args: dict[str, Any]) -> object:
        return [{"name": name, "args": {"budget": -1}}]


class BadModel(Mock):
    def interpret(self, *args: Any) -> Any:
        return {"intent": "book"}


@pytest.mark.parametrize("model", [BadArgs(), BadModel(), Loop()])
def test_rejected(model: Mock) -> None:
    s = turn(Agent(clock=clock, provider=model))
    assert s["error"] and s["calls"] == 0 and s["status"] == "failed"


def test_limit() -> None:
    s = turn(Agent(clock=clock, limit=3))
    assert s["error"] == "step limit" and s["steps"] == 3 and not s["calls"]


def test_continuity() -> None:
    a = Agent(clock=clock)
    first = turn(a)
    second = turn(a, "details")
    assert (
        second["messages"][:2] == first["messages"]
        and second["request_id"] != first["request_id"]
    )
    assert a.inspect("u", "main")["selected"] == "F1"


def test_isolation() -> None:
    a = Agent(clock=clock)
    turn(a)
    assert not turn(a, "details", "other")["calls"]
    assert not turn(a, "details", user="v")["calls"]
    assert a.inspect("u", "main")["results"]


def test_reset() -> None:
    a = Agent(clock=clock)
    turn(a)
    a.reset("u", "main")
    assert not a.inspect("u", "main") and not a.traces
    assert not turn(a, "details")["calls"]


def test_invalidate() -> None:
    a = Agent(clock=clock, faults=["", "", "permanent"])
    turn(a)
    turn(a, "details")
    s = turn(a, correction)
    assert s["selected"] is None and s["results"] == []
    assert not turn(a, "details")["calls"]
    s = turn(a, "new train to Goa")
    assert not s["trip"]["origin"] and not s["trip"]["travel_date"]


def test_baseline() -> None:
    asyncio.run(evaluate())


@pytest.mark.parametrize(
    "line",
    ["change hotel to Goa", "change my name to Mumbai", "Mumbai instead of Paris"],
)
def test_unrelated(line: str) -> None:
    a = Agent(clock=clock)
    s = turn(a)
    updated = turn(a, line)
    assert updated["trip"] == s["trip"] and updated["calls"] == 0


def test_clear_and_switch() -> None:
    a = Agent(clock=clock)
    turn(a)
    assert turn(a, "first flight details")["tool"] == "get_flight_details"
    s = turn(a, "clear destination")
    assert not s["results"] and not s["trip"]["destination"] and s["calls"] == 0
