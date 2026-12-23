"""Optional macOS local speech smoke. Synthesized data only, no microphone."""

import asyncio
import json
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from time import perf_counter

import numpy as np
from faster_whisper import WhisperModel  # type: ignore[import-untyped]

from eval.local_models import cached
from recall.durable.storage import uid
from recall.memory.flow import Memory
from recall.memory.repository import RAM
from recall.voice.bridge import Bridge, clean


def synth(text: str, folder: Path, label: str) -> Path:
    a = folder / (label + ".aiff")
    w = a.with_suffix(".wav")
    subprocess.run(["say", "-o", str(a), text], check=True, timeout=15)
    subprocess.run(
        ["afconvert", "-f", "WAVE", "-d", "LEI16@16000", str(a), str(w)],
        check=True,
        timeout=15,
    )
    return w


def distance(a: list[str], b: list[str]) -> int:
    d = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        new = [i]
        for j, y in enumerate(b, 1):
            new.append(min(d[j] + 1, new[-1] + 1, d[j - 1] + int(x != y)))
        d = new
    return d[-1]


async def demo() -> None:
    model = WhisperModel(
        str(cached("Systran/faster-whisper-base")),
        device="cpu",
        compute_type="int8",
        local_files_only=True,
    )
    out = Path(sys.argv[1])
    out.mkdir(exist_ok=True)
    for i, text in enumerate(
        [
            "Find a flight from Pune to Goa tomorrow.",
            "Find a flight from Delhi to Mumbai tomorrow.",
            "I prefer evening flights.",
        ]
    ):
        b = Bridge(uid(), Memory(RAM()))
        with tempfile.TemporaryDirectory() as tmp:
            path = synth(text, Path(tmp), "input")
            with wave.open(str(path)) as f:
                samples = (
                    np.frombuffer(f.readframes(f.getnframes()), dtype="<i2").astype(
                        "float32"
                    )
                    / 32768
                )
            start = perf_counter()
            transcript = " ".join(
                s.text.strip() for s in model.transcribe(samples, language="en")[0]
            )
            asr = (perf_counter() - start) * 1000
            if not transcript:
                raise ValueError("No speech recognized")
            result = await b.final(uid(), transcript)
            assert result
            audio = synth(result.response, out, "reply" + str(i))
            print(
                json.dumps(
                    {
                        "reference": text,
                        "recognized": transcript,
                        "errors": distance(
                            clean(text).split(), clean(transcript).split()
                        ),
                        "words": len(text.split()),
                        "response": result.response,
                        "asr_ms": round(asr, 1),
                        "batch_to_wav_ms": round((perf_counter() - start) * 1000, 1),
                        "wav_bytes": audio.stat().st_size,
                    }
                ),
                flush=True,
            )


if __name__ == "__main__":
    asyncio.run(demo())
