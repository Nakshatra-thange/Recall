"""Subprocess crash fixture. Only targets the isolated test service."""

import asyncio
import sys

from recall.durable.service import Service
from recall.memory.flow import Memory
from recall.memory.repository import RAM


async def main() -> None:
    user, point, wid, arg = sys.argv[1:]
    service = Service(Memory(RAM()), test=True)
    if point == "interrupt":
        result = await service.call(user, "select", wid, "1")
        assert result["interrupt_id"]
        return
    await service.call(user, "approve" if wid else "create", wid, arg, crash=point)


if __name__ == "__main__":
    asyncio.run(main())
