import hashlib
import json
import math
import re
from typing import Protocol
from urllib.request import Request, urlopen


class Encoder(Protocol):
    model: str

    def batch(self, texts: list[str]) -> list[list[float]]: ...


class Synthetic:
    model = "hash-v1"

    def batch(self, texts: list[str]) -> list[list[float]]:
        rows = []
        for text in texts:
            row = [0.0] * 384
            for word in re.findall(r"\w+", text.lower()):
                row[int(hashlib.sha256(word.encode()).hexdigest(), 16) % 384] += 1
            rows.append(row)
        return rows


class Local:
    def __init__(
        self,
        model: str = "sentence-transformers/all-MiniLM-L6-v2",
        url: str = "http://127.0.0.1:8080/embed",
    ):
        self.model = model
        self.url = url

    def batch(self, texts: list[str]) -> list[list[float]]:
        req = Request(
            self.url,
            data=json.dumps({"inputs": texts}).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urlopen(req, timeout=2) as r:
            rows: list[list[float]] = json.load(r)
        if len(rows) != len(texts) or any(
            len(v) != 384 or not all(math.isfinite(x) for x in v) for v in rows
        ):
            raise ValueError("invalid batch")
        return rows


def encode(provider: Encoder, text: str) -> list[float] | None:
    try:
        v = provider.batch([text])[0]
        n = math.hypot(*v)
        if len(v) == 384 and n and math.isfinite(n):
            return [x / n for x in v]
    except (OSError, ValueError, IndexError, TypeError, KeyError):
        pass
    return None
