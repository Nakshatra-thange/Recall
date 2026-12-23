"""Single-developer, loopback-only console. Serve the production React bundle."""

import asyncio
import hashlib
import hmac
import os
from datetime import timedelta
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from recall.durable.service import Service
from recall.durable.storage import Data, uid
from recall.memory.embedding import Local
from recall.memory.flow import Memory
from recall.memory.repository import RAM, Postgres
from recall.voice.bridge import Bridge


def participant(room: str) -> str:
    raw = room + "|" + os.getenv("RECALL_DEV_USER", "demo")
    return (
        "dev-"
        + hmac.new(
            os.environ["LIVEKIT_API_SECRET"].encode(), raw.encode(), hashlib.sha256
        ).hexdigest()[:32]
    )


def resolve(room: str, identity: str) -> str:
    if not room.startswith("recall-") or not hmac.compare_digest(
        identity, participant(room)
    ):
        raise PermissionError()
    return os.getenv("RECALL_DEV_USER", "demo")


async def create_bridge(user: str) -> Bridge:
    if os.getenv("POSTGRES_PASSWORD"):
        repo = await asyncio.to_thread(
            Postgres,
            encoder=Local(os.environ["RECALL_EMBED_ID"])
            if os.getenv("RECALL_EMBED_ID")
            else None,
        )
        memory = Memory(repo)
        service = Service(memory)
        await service.setup()
        return Bridge(user, memory, service)
    return Bridge(user, Memory(RAM()))


async def release(b: Bridge) -> None:
    b.close()
    if b.jobs:
        await asyncio.gather(*b.jobs, return_exceptions=True)
    if isinstance(b.memory.repo, Postgres):
        await asyncio.to_thread(b.memory.repo.pool.close)
    from recall.voice.model import Remote

    if isinstance(b.model, Remote):
        await asyncio.to_thread(b.model.http.close)


app = FastAPI(docs_url=None, redoc_url=None)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)
sessions: dict[str, Bridge] = {}


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")
    session: str = ""
    turn: str = Field(default="", max_length=80)
    text: str = Field(default="", max_length=1000)


@app.post("/api/{action}")
async def api(action: str, body: Input, request: Request) -> Data:
    if request.headers.get("origin") not in (
        "http://localhost:8090",
        "http://127.0.0.1:8090",
    ):
        raise HTTPException(403)
    if action == "connect":
        if len(sessions) >= 12:
            raise HTTPException(429)
        connected = await create_bridge(os.getenv("RECALL_DEV_USER", "demo"))
        sessions[connected.session] = connected
        return {"session": connected.session, "persistent": bool(connected.service)}
    b = sessions.get(body.session, None)
    if not b:
        raise HTTPException(403)
    if action == "disconnect":
        sessions.pop(b.session, None)
        await release(b)
        return {}
    if action == "interrupt":
        b.interrupt()
        return {}
    if action == "voice":
        from livekit import api as lk

        if not all(
            os.getenv(k)
            for k in (
                "LIVEKIT_URL",
                "LIVEKIT_API_KEY",
                "LIVEKIT_API_SECRET",
                "SARVAM_API_KEY",
            )
        ):
            raise HTTPException(
                503, "Voice credentials unavailable. Text remains available."
            )
        room = "recall-" + uid()
        token = (
            lk.AccessToken()
            .with_identity(participant(room))
            .with_ttl(timedelta(minutes=10))
            .with_grants(
                lk.VideoGrants(
                    room_join=True,
                    room=room,
                    can_publish=True,
                    can_subscribe=True,
                    can_publish_data=True,
                )
            )
            .to_jwt()
        )
        return {"url": os.environ["LIVEKIT_URL"], "token": token}
    if action == "turn" and body.turn and body.text.strip():
        result = await b.final(body.turn, body.text, 1)
        if not result:
            return {}
        b.delivered(result)
        return result.event()
    raise HTTPException(400)


app.mount(
    "/",
    StaticFiles(
        directory=Path(__file__).parents[3] / "web/dist", html=True, check_dir=False
    ),
)
