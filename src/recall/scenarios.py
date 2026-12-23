import asyncio
import json
from datetime import datetime
from time import perf_counter
from typing import Any

from recall.agent.graph import Agent
from recall.providers.mock import Mock


def clock() -> datetime:
    return datetime.fromisoformat("2026-12-23T20:00:00+00:00")


complete = "flight from Pune to Bangalore tomorrow"
correction = "Actually, make it Mumbai instead of Pune."
scripts = {
    "complete": [complete],
    "missing-date": ["flight from Pune to Bangalore"],
    "corrected-date": [complete, "change date to 2026-12-28"],
    "invalid-date": ["flight from Pune to Bangalore 2026-02-30"],
    "timeout": [complete],
    "looping-model": [complete],
    "conversation": [
        "Find me a flight to Bangalore.",
        "Pune.",
        "Tomorrow.",
        correction,
    ],
}


class Loop(Mock):
    def plan(self, name: str, args: dict[str, Any]) -> object:
        return [{"name": name, "args": args}] * 2


async def evaluate(debug: bool = False, only: str = "") -> None:
    for name, lines in scripts.items():
        if only and name != only:
            continue
        a = Agent(
            provider=Loop() if name == "looping-model" else Mock(),
            faults=["timeout"] * 2 if name == "timeout" else [],
            clock=clock,
            timeout=0.05 if name == "timeout" else 0.5,
        )
        for i, line in enumerate(lines):
            start = perf_counter()
            s = await a.turn("demo", name, line, debug)
            if only:
                print(line, s["response"])
            elapsed = round((perf_counter() - start) * 1000, 2)
            final = i == len(lines) - 1
            failed = name in ("timeout", "looping-model", "invalid-date")
            partial = name == "missing-date" or (name == "conversation" and i < 2)
            status = "failed" if failed else "clarify" if partial else "success"
            expected = {
                "origin": "Mumbai"
                if name == "conversation" and final
                else None
                if name == "conversation" and i == 0
                else "Pune",
                "destination": "Bangalore",
                "travel_date": None
                if partial
                else "2026-12-28"
                if name == "corrected-date" and final
                else "2026-12-25",
                "mode": "flight",
                "budget": None,
                "passengers": None,
                "departure": None,
            }
            if name == "invalid-date":
                expected = {}
            tool = "" if partial or name == "invalid-date" else "search_flights"
            args = {k: v for k, v in expected.items() if k != "mode"} if tool else {}
            correct = sum(s["trip"][k] == v for k, v in expected.items())
            checks = {
                "task": s["status"] == status
                and bool(s.get("results")) == (status == "success"),
                "slots": correct == len(expected),
                "selection": s["tool"] == tool,
                "arguments": s["args"] == args,
                "isolation": not a.inspect("demo", "other"),
                "retry": s["retries"] == int(name == "timeout"),
                "count": s["calls"]
                == (2 if name == "timeout" else int(status == "success")),
            }
            print(
                json.dumps(
                    dict(
                        case=name,
                        turn=i + 1,
                        steps=s["steps"],
                        calls=s["calls"],
                        retries=s["retries"],
                        ms=elapsed,
                        correct_slots=correct,
                        total_slots=len(expected),
                        correction=checks["slots"]
                        if final and len(lines) > 1
                        else None,
                        **checks,
                    )
                )
            )
            if not all(checks.values()):
                raise RuntimeError(name)


if __name__ == "__main__":
    asyncio.run(evaluate())
