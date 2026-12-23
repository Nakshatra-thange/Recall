import asyncio
import json

from recall.agent.graph import Agent
from recall.memory.flow import Memory
from recall.memory.policy import consolidate
from recall.memory.repository import RAM
from recall.scenarios import clock, complete


async def measure() -> None:
    memory = Memory(RAM())
    agent = Agent(memory=memory, clock=clock)
    for _ in range(3):
        await agent.turn("demo", "one", complete)
    for name in ["before", "after"]:
        if name == "after":
            consolidate(memory.repo, "demo", clock())
        await agent.turn("demo", name, "previous Bangalore trip")
        session = memory.last["demo", name]
        print(
            name,
            len(session.retrieved),
            len(json.dumps(session.context).encode()),
            session.read_ms,
        )


if __name__ == "__main__":
    asyncio.run(measure())
