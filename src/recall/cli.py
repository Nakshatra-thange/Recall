import argparse
import asyncio
import json
import os
from datetime import UTC, datetime
from uuid import uuid4

from recall.agent.graph import Agent
from recall.durable.service import Service
from recall.memory.flow import STORAGE, Memory
from recall.memory.policy import consolidate, rank
from recall.memory.repository import RAM, Postgres, Repository
from recall.scenarios import evaluate, scripts


async def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--debug", action="store_true")
    p.add_argument("--demo", choices=["all", *scripts])
    p.add_argument("--postgres", action="store_true")
    opts = p.parse_args()
    debug = opts.debug
    if opts.demo:
        await evaluate(debug) if opts.demo == "all" else await evaluate(
            debug, opts.demo
        )
        return
    user = "local"
    repo: Repository
    try:
        repo = Postgres() if opts.postgres else RAM()
    except (*STORAGE, KeyError):
        print("PostgreSQL unavailable. Check Compose and exported configuration.")
        return
    memory = Memory(repo)
    a = Agent(memory=memory, zone=os.getenv("RECALL_TIMEZONE", "Asia/Kolkata"))
    service = Service(memory) if opts.postgres else None
    if service:
        try:
            await service.setup()
        except STORAGE:
            print("Workflow database unavailable")
            return
    thread = "main"
    while True:
        try:
            line = input(f"[{thread}] > ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if line == "/quit":
            break
        if line.lower() in ("continue my previous task", "continue"):
            line = "/resume"
        op, _, rest = line.partition(" ")
        if op in {
            "/reserve",
            "/tasks",
            "/task",
            "/resume",
            "/recover",
            "/cancel",
            "/actions",
            "/events",
            "/approve",
            "/reject",
            "/edit",
            "/select",
            "/modify",
            "/checkpoints",
            "/inspect",
            "/fork",
        }:
            if not service:
                print("Use --postgres for simulated workflows.")
                continue
            wid, _, arg = rest.partition(" ")
            if op == "/reserve":
                op, wid, arg = "/create", "", rest
            try:
                print(
                    json.dumps(
                        await service.call(user, op[1:], wid, arg),
                        default=str,
                        indent=2,
                    )
                )
            except (ValueError, PermissionError) as exc:
                print(exc)
            except STORAGE:
                print("Inspect tasks and recover before retrying.")
            continue
        now = datetime.now(UTC)
        session = memory.last.get((user, thread))
        if line.startswith("/forget "):
            line = "Forget my " + line[8:] + " preference."
        try:
            if line.startswith("/user "):
                from recall.memory.repository import scope

                scope(line[6:], "semantic")
                user = line[6:]
                thread = "main"
                continue
            if line in ("/memory", "/memory semantic", "/memory episodic"):
                for kind in ("semantic", "episodic"):
                    if line == "/memory" or line.endswith(kind):
                        for row, _ in repo.read(
                            user, "semantic" if kind == "semantic" else "episodic", now
                        ):
                            print(row.model_dump_json())
                continue
            if line == "/context":
                print(json.dumps(session.context if session else {}, indent=2))
                continue
            if line.startswith("/retrieve "):
                for row, score in rank(repo, user, line[10:], now):
                    print(score, row.model_dump_json())
                continue
            if line == "/consolidate":
                print("Duplicates removed", consolidate(repo, user, now))
                continue
        except (*STORAGE, PermissionError):
            print("Inspection unavailable or invalid identity")
            continue
        if line == "/new":
            thread = uuid4().hex[:8]
        elif line.startswith("/use ") and line[5:].strip():
            thread = line[5:].strip()
        elif line == "/debug":
            debug = not debug
            print("debug", debug)
        elif line == "/reset":
            a.reset(user, thread)
            memory.last.pop((user, thread), None)
        elif line == "/state":
            print(json.dumps(a.inspect(user, thread), indent=2))
        elif line == "/trace":
            print(json.dumps(a.traces.get(a.key(user, thread), []), indent=2))
        elif line:
            try:
                print((await a.turn(user, thread, line, debug))["response"])
                if debug:
                    info = memory.last[user, thread]
                    print(
                        json.dumps(
                            {
                                "memory_stage": info.stage,
                                "operation": info.operation,
                                "read_ms": info.read_ms,
                                "write_ms": info.write_ms,
                                "retrieved": info.retrieved,
                            }
                        )
                    )
                for warning in memory.last[user, thread].warnings:
                    print(warning)
            except ValueError as e:
                print(e)


if __name__ == "__main__":
    asyncio.run(main())
