"""Deterministic PCM harness. Tone fixtures map to transcripts, not a speech recognizer."""

import asyncio
from collections.abc import AsyncIterator, Callable
from time import perf_counter
from typing import Protocol

from recall.voice.bridge import Bridge, Turn


class Detector(Protocol):
    def active(self, pcm: bytes) -> bool: ...


class Endpoint(Protocol):
    def ready(self, silent_frames: int) -> bool: ...


class Recognizer(Protocol):
    def stream(self, pcm: bytes) -> AsyncIterator[tuple[str, bool]]: ...


class Synthesizer(Protocol):
    def audio(self, text: str) -> AsyncIterator[bytes]: ...


class Tones:
    def __init__(self, reference: str):
        self.reference = reference

    def active(self, pcm: bytes) -> bool:
        return any(pcm)

    def ready(self, silent_frames: int) -> bool:
        return silent_frames >= 1

    async def stream(self, pcm: bytes) -> AsyncIterator[tuple[str, bool]]:
        if pcm != tone:
            raise ValueError("unknown fixture")
        yield self.reference[:5], False
        await asyncio.sleep(0)
        yield self.reference, True

    async def audio(self, text: str) -> AsyncIterator[bytes]:
        for _ in text.split():
            await asyncio.sleep(0)
            yield tone


tone = b"\x00\x20\x00\xe0" * 80


class Pipeline:
    def __init__(
        self,
        b: Bridge,
        vad: Detector,
        endpoint: Endpoint,
        asr: Recognizer,
        tts: Synthesizer,
        timeout: float = 2,
    ):
        self.b = b
        self.vad = vad
        self.endpoint = endpoint
        self.asr = asr
        self.tts = tts
        self.timeout = timeout
        self.frames: list[bytes] = []
        self.playing: Turn | None = None

    def barge(self) -> None:
        t = self.playing
        if t:
            t.times["barge"] = perf_counter()
        self.b.interrupt()
        if t:
            t.times["detected"] = perf_counter()
            self.playing = None
            t.times["stop"] = perf_counter()

    async def run(
        self,
        key: str,
        frames: list[bytes],
        confidence: float = 0,
        on_frame: Callable[[], None] | None = None,
    ) -> Turn | None:
        times: dict[str, float] = {}
        pcm = bytearray()
        silent = 0
        for frame in frames:
            if self.vad.active(frame):
                if not pcm:
                    self.barge()
                    times["onset"] = perf_counter()
                pcm.extend(frame)
                silent = 0
            elif pcm:
                silent += 1
                if self.endpoint.ready(silent):
                    times["end"] = perf_counter()
                    break
        if "end" not in times:
            return None
        generation = self.b.generation
        async with asyncio.timeout(self.timeout):
            async for text, final in self.asr.stream(bytes(pcm)):
                if not text.strip():
                    raise ValueError("empty transcript")
                times.setdefault("final" if final else "partial", perf_counter())
                if final:
                    break
        if "final" not in times or generation != self.b.generation:
            return None
        times["decision"] = perf_counter()
        result = await self.b.final(key, text, confidence, times=times)
        if not result:
            return None
        self.playing = result
        try:
            times["tts_start"] = perf_counter()
            async with asyncio.timeout(self.timeout):
                async for chunk in self.tts.audio(result.response):
                    if not self.b.fresh(result):
                        return result
                    times.setdefault("frame", perf_counter())
                    self.frames.append(chunk)
                    times.setdefault("playback_start", perf_counter())
                    if on_frame:
                        on_frame()
            if self.b.fresh(result) and "frame" in times:
                times["playback_end"] = perf_counter()
                self.b.delivered(result)
            return result
        finally:
            if self.playing is result:
                self.playing = None
