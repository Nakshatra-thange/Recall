"""LiveKit participant media. LangGraph owns every response and reservation."""

import asyncio
import json
import os
from collections.abc import AsyncIterable, AsyncIterator
from time import perf_counter
from typing import Any

from livekit import rtc
from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    JobContext,
    StopResponse,
    cli,
    llm,
    room_io,
    stt,
)
from livekit.agents.voice.agent import ModelSettings
from livekit.plugins import sarvam, silero

from recall.durable.storage import Data
from recall.voice.bridge import APPROVE, Bridge, Turn, clean
from recall.voice.server import create_bridge, release, resolve

server = AgentServer()


def confirm(model: Any, pcm: bytes, expected: str) -> float:
    import numpy as np

    samples = np.frombuffer(pcm, dtype="<i2").astype("float32") / 32768
    segments = list(
        model.transcribe(samples, language="en", condition_on_previous_text=False)[0]
    )
    if not segments or clean(" ".join(s.text for s in segments)) != expected:
        return 0
    return (
        1
        if all(s.avg_logprob > -0.35 and s.no_speech_prob < 0.2 for s in segments)
        else 0
    )


class Voice(Agent):
    def __init__(self, b: Bridge, room: rtc.Room, identity: str, verifier: Any = None):
        super().__init__(instructions="Read verified simulation output only.")
        self.b = b
        self.room = room
        self.identity = identity
        self.verifier = verifier
        self.times: dict[str, float] = {}
        self.pcm = bytearray()
        self.playing: Turn | None = None
        self.tasks: set[asyncio.Task[None]] = set()
        self.provider_id = ""

    def schedule(self, coro: Any) -> None:
        task = asyncio.create_task(coro)
        self.tasks.add(task)

        def finished(result: asyncio.Task[None]) -> None:
            self.tasks.discard(result)
            if not result.cancelled() and result.exception():
                self.b.presented = {}
                import logging

                logging.getLogger(__name__).warning(
                    "Voice delivery failed: %s", type(result.exception()).__name__
                )

        task.add_done_callback(finished)

    async def send(self, data: Data) -> None:
        if not self.b.closed:
            await self.room.local_participant.publish_data(
                json.dumps(data, default=str),
                reliable=True,
                destination_identities=[self.identity],
                topic="recall",
            )

    async def stt_node(
        self, audio: AsyncIterable[rtc.AudioFrame], model_settings: ModelSettings
    ) -> AsyncIterator[stt.SpeechEvent]:
        async def capture() -> AsyncIterator[rtc.AudioFrame]:
            resampler = None
            async for frame in audio:
                if self.verifier and frame.num_channels == 1:
                    if resampler is None:
                        resampler = rtc.AudioResampler(frame.sample_rate, 16000)
                    for part in resampler.push(frame):
                        self.pcm.extend(bytes(part.data))
                    del self.pcm[:-320000]
                yield frame

        async for event in Agent.default.stt_node(self, capture(), model_settings):
            yield event

    async def tts_node(
        self, text: AsyncIterable[str], model_settings: ModelSettings
    ) -> AsyncIterator[rtc.AudioFrame]:
        t = self.playing
        async for frame in Agent.default.tts_node(self, text, model_settings):
            if not t or not self.b.fresh(t):
                return
            t.times.setdefault("frame", perf_counter())
            yield frame

    async def on_user_turn_completed(
        self, turn_ctx: llm.ChatContext, new_message: llm.ChatMessage
    ) -> None:
        text = new_message.text_content or ""
        stamps = self.times
        self.times = {}
        stamps["decision"] = perf_counter()
        identifier = self.provider_id or new_message.id
        self.provider_id = ""
        audio = bytes(self.pcm)
        self.pcm.clear()
        self.schedule(self.reply(identifier, text, stamps, audio))
        raise StopResponse()

    async def reply(
        self,
        key: str,
        text: str,
        times: dict[str, float],
        pcm: bytes = b"",
        typed: bool = False,
    ) -> None:
        generation = self.b.generation
        confidence = float(typed)
        if (
            not typed
            and clean(text) in (APPROVE, "i reject this simulated reservation")
            and self.verifier
            and pcm
        ):
            try:
                confidence = await asyncio.wait_for(
                    asyncio.to_thread(confirm, self.verifier, pcm, clean(text)), 4
                )
            except (TimeoutError, ValueError, RuntimeError):
                confidence = 0
        if generation != self.b.generation or self.b.closed or key in self.b.seen:
            return
        await self.send({"state": "thinking"})
        if generation != self.b.generation or self.b.closed:
            return
        if not text.strip() or len(text) > 1000:
            return
        t = await self.b.final(key, text, confidence, times=times)
        if not t or not self.b.fresh(t):
            return
        await self.send(t.event())
        if not self.b.fresh(t):
            return
        self.playing = t
        t.times["tts_start"] = perf_counter()
        speech = self.session.say(t.response, allow_interruptions=True)
        try:
            await asyncio.wait_for(speech.wait_for_playout(), 30)
        except TimeoutError:
            speech.interrupt(force=True)
            self.playing = None
            await self.send({"state": "listening"})
            return
        if not speech.interrupted and self.b.fresh(t) and "frame" in t.times:
            t.times["playback_end"] = perf_counter()
            self.b.delivered(t)
            await self.send(t.event())
        if self.playing is t:
            self.playing = None


@server.rtc_session()
async def entry(ctx: JobContext) -> None:
    await ctx.connect()
    peer = await ctx.wait_for_participant()
    identity = peer.identity
    user = resolve(ctx.room.name, identity)
    bridge = await create_bridge(user)
    verifier = None
    if path := os.getenv("RECALL_CONFIRM_MODEL"):
        from faster_whisper import WhisperModel  # type: ignore[import-untyped]

        verifier = await asyncio.to_thread(
            WhisperModel, path, device="cpu", compute_type="int8", local_files_only=True
        )
    voice = Voice(bridge, ctx.room, identity, verifier)
    detector: Any = "vad"
    if os.getenv("RECALL_TURN") == "multilingual":
        from livekit.plugins.turn_detector.multilingual import MultilingualModel

        detector = MultilingualModel()
    session: AgentSession[Any] = AgentSession(
        stt=sarvam.STT(
            language=os.getenv("RECALL_LANGUAGE", "en-IN"),
            model=os.environ["RECALL_STT_MODEL"],
        ),
        tts=sarvam.TTS(
            target_language_code=os.getenv("RECALL_LANGUAGE", "en-IN"),
            model=os.environ["RECALL_TTS_MODEL"],
            speaker=os.getenv("RECALL_SPEAKER"),
        ),
        vad=silero.VAD.load(),
        turn_handling={
            "turn_detection": detector,
            "preemptive_generation": {"enabled": False},
            "interruption": {"enabled": True},
            "endpointing": {"min_delay": 0.4, "max_delay": 2.5},
        },
    )

    @session.on("user_transcription_timeout")
    def transcription_timeout(e: Any) -> None:
        voice.times = {}
        voice.pcm.clear()
        voice.provider_id = ""
        voice.schedule(
            voice.send(
                {
                    "state": "listening",
                    "partial": "Transcript unavailable. Please repeat.",
                }
            )
        )

    @session.on("user_input_transcribed")
    def transcript(e: Any) -> None:
        voice.times.setdefault("final" if e.is_final else "partial", perf_counter())
        if e.is_final:
            voice.provider_id = e.item_id or ""
        voice.schedule(voice.send({"partial": e.transcript}))

    @session.on("user_state_changed")
    def state(e: Any) -> None:
        if e.new_state == "speaking":
            voice.times["onset"] = perf_counter()
            bridge.interrupt()
            if voice.playing:
                prior = voice.playing
                prior.times["detected"] = perf_counter()

                def stopped(_: Any) -> None:
                    prior.times["stop"] = perf_counter()
                    voice.schedule(voice.send(prior.event()))

                session.interrupt(force=True).add_done_callback(stopped)
        elif e.old_state == "speaking":
            voice.times["end"] = perf_counter()

    @session.on("agent_state_changed")
    def agent_state(e: Any) -> None:
        if e.new_state == "speaking" and voice.playing:
            voice.playing.times["playback_start"] = perf_counter()
        voice.schedule(voice.send({"state": e.new_state}))

    @ctx.room.on("data_received")
    def receive(packet: rtc.DataPacket) -> None:
        if (
            not packet.participant
            or packet.participant.identity != identity
            or packet.topic != "recall-text"
        ):
            return
        try:
            data = json.loads(packet.data)
            if (
                isinstance(data["turn"], str)
                and isinstance(data["text"], str)
                and 0 < len(data["text"]) <= 1000
            ):
                if data["turn"] in bridge.seen:
                    return
                bridge.interrupt()
                if voice.playing:
                    session.interrupt(force=True)
                voice.schedule(voice.reply(data["turn"], data["text"], {}, typed=True))
        except (ValueError, KeyError, TypeError):
            return

    async def shutdown() -> None:
        await release(bridge)

    ctx.add_shutdown_callback(shutdown)
    await session.start(
        agent=voice,
        room=ctx.room,
        room_options=room_io.RoomOptions(
            participant_identity=identity, text_input=False
        ),
        record=False,
    )


if __name__ == "__main__":
    cli.run_app(server)
