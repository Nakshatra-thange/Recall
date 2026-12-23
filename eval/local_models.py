"""Offline, explicitly requested local model smoke checks. Never fetch weights."""

import json
import os
import sys
import threading
import wave
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from time import perf_counter
from typing import Any

from recall.durable.storage import uid
from recall.memory.embedding import Local
from recall.memory.policy import extract, record
from recall.memory.repository import Postgres
from recall.scenarios import clock


def cached(model: str) -> Path:
    root = (
        Path.home() / ".cache/huggingface/hub" / ("models--" + model.replace("/", "--"))
    )
    return root / "snapshots" / (root / "refs/main").read_text().strip()


def audio(path: str) -> None:
    import numpy as np
    from faster_whisper import WhisperModel  # type: ignore[import-untyped]

    model = WhisperModel(
        str(cached("Systran/faster-whisper-base")),
        device="cpu",
        compute_type="int8",
        local_files_only=True,
    )
    with wave.open(path) as f:
        assert (f.getframerate(), f.getnchannels(), f.getsampwidth()) == (16000, 1, 2)
        frames = (
            np.frombuffer(f.readframes(f.getnframes()), dtype="<i2").astype("float32")
            / 32768
        )
    start = perf_counter()
    print(
        "ASR",
        " ".join(s.text for s in model.transcribe(frames, language="en")[0]),
        (perf_counter() - start) * 1000,
    )


def embeddings() -> None:
    import torch
    from transformers import AutoModel, AutoTokenizer

    name = os.getenv("RECALL_EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
    folder = cached(name)
    tokenizer = AutoTokenizer.from_pretrained(str(folder), local_files_only=True)
    model = AutoModel.from_pretrained(str(folder), local_files_only=True).eval()

    def embed(texts: list[str]) -> Any:
        data = tokenizer(texts, padding=True, truncation=True, return_tensors="pt")
        with torch.no_grad():
            hidden = model(**data).last_hidden_state
            mask = data["attention_mask"].unsqueeze(-1)
            return torch.nn.functional.normalize(
                (hidden * mask).sum(1) / mask.sum(1)
            ).tolist()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            raw = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            result = json.dumps(embed(raw["inputs"])).encode()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(result)

    with HTTPServer(("127.0.0.1", 0), Handler) as http:
        threading.Thread(target=http.serve_forever, daemon=True).start()
        encoder = Local(
            name + "@" + folder.name, f"http://127.0.0.1:{http.server_port}/embed"
        )
        texts = [
            "a plane departing after sunset",
            "an evening flight",
            "a recipe for cake",
        ]
        embed(["warmup"])
        start = perf_counter()
        v = encoder.batch(texts)
        print(encoder.model, len(v[0]), "batch ms", (perf_counter() - start) * 1000)
        repo = Postgres(True, encoder)
        try:
            u = uid()
            for text in texts[1:]:
                r = record(u, extract("I prefer evening", "smoke", uid(), []), clock())
                r.content = text
                r.kind = "episodic"
                r.slot = r.source
                repo.write(u, r)
            hits = repo.read(u, "episodic", clock(), query=texts[0])
            print([(r.content, score) for r, score in hits])
            assert hits[0][0].content == texts[1] and hits[0][1] > hits[1][1]
        finally:
            repo.pool.close()
            http.shutdown()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        audio(sys.argv[1])
    else:
        embeddings()
