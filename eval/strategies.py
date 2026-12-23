"""Offline, owner-scoped comparison snapshots. No labels accepted by readers."""

import json
from datetime import timedelta
from time import perf_counter
from typing import Any

from eval.local_models import cached
from recall.memory.policy import Candidate, consolidate, extract, rank, record
from recall.memory.repository import RAM, lexical
from recall.scenarios import clock

Row = dict[str, Any]


def ms(t: float) -> float:
    return round((perf_counter() - t) * 1000, 4)


class Index:
    model = "sentence-transformers/all-MiniLM-L6-v2"

    def __init__(self) -> None:
        import torch
        from transformers import AutoModel, AutoTokenizer

        self.torch = torch
        path = cached(self.model)
        self.version = path.name
        self.tokenizer = AutoTokenizer.from_pretrained(str(path), local_files_only=True)
        self.net = AutoModel.from_pretrained(str(path), local_files_only=True).eval()
        self.vectors: dict[str, list[float]] = {}
        self.encode(["warmup"])

    def encode(self, texts: list[str]) -> list[list[float]]:
        data = self.tokenizer(texts, padding=True, truncation=True, return_tensors="pt")
        with self.torch.no_grad():
            h = self.net(**data).last_hidden_state
            mask = data["attention_mask"].unsqueeze(-1)
            result: list[list[float]] = self.torch.nn.functional.normalize(
                (h * mask).sum(1) / mask.sum(1)
            ).tolist()
            return result

    def batch(self, texts: list[str]) -> list[list[float]]:
        missing = list(dict.fromkeys(t for t in texts if t not in self.vectors))
        for i in range(0, len(missing), 32):
            group = missing[i : i + 32]
            self.vectors.update(zip(group, self.encode(group), strict=True))
        return [self.vectors[t] for t in texts]

    def size(self, s: str) -> int:
        return len(self.tokenizer.encode(s, add_special_tokens=False))


def padded(history: list[Row], n: int, user: str) -> list[Row]:
    extra = []
    for i in range(len(history), n):
        place = ["Jaipur", "Goa", "Mumbai", "Delhi", "Kolkata"][(i // 4) % 5]
        topic = [
            "wheelchair access",
            "cabin baggage",
            "station parking",
            "meal service",
            "refund terms",
            "a connecting bus",
            "lounge hours",
        ][(i // 20) % 7]
        text = [
            f"Does {place} have {topic}?",
            f"Please check {topic} with the operator.",
            f"Can you send details for {place} on day {i % 28 + 1}?",
            "Which departure are you considering?",
        ][i % 4]
        extra.append(
            {
                "owner": user,
                "id": str(i + 1),
                "day": -1,
                "role": "assistant" if i % 2 else "user",
                "text": text,
                "expired": False,
                "call": f"pad{i // 4}",
            }
        )
    return history + extra


def event(x: Row) -> Candidate:
    if x["role"] == "verified":
        return Candidate(
            kind="episodic",
            slot=x["id"],
            thread=x["call"],
            source=x["id"],
            content=x["text"],
            op="ADD",
            reason="verified simulated search",
        )
    return extract(x["text"], x["call"], x["id"], [])


def view(x: Row) -> Row:
    return {k: x[k] for k in ("id", "day", "call", "role", "text")}


class Snapshot:
    def __init__(self, index: Index, user: str, history: list[Row], arm: str):
        self.index = index
        self.user = user
        self.arm = arm
        self.repo = RAM(index)
        self.rows: dict[str, Row] = {}
        self.ops = []
        self.merged = 0
        if arm == "A":
            return
        for i, x in enumerate(history):
            if x["owner"] != user:
                continue
            c = event(x)
            if c.op == "DELETE":
                self.rows = {
                    j: v for j, v in self.rows.items() if event(v).slot != c.slot
                }
            if not x["expired"]:
                self.rows[x["id"]] = view(x)
            if arm in ("B", "C", "keyword") or c.op == "NOOP":
                continue
            r = record(
                user,
                c,
                clock()
                + timedelta(
                    days=x["day"] if arm != "arrival" else -1, seconds=i - 1000
                ),
            )
            r.id = x["id"]
            if x["expired"]:
                r.expires = clock() - timedelta(hours=1)
            self.ops.append(self.repo.write(user, r))
        if arm != "duplicates":
            self.merged = consolidate(self.repo, user, clock())
        if arm in ("C", "D", "arrival", "duplicates", "all", "unbounded", "noFacts"):
            index.batch(
                [
                    x["text"]
                    for x in self.rows.values()
                    if arm == "C" or x["role"] == "verified"
                ]
            )

    def retrieve(self, q: str, key: str) -> tuple[list[Row], Row]:
        a = self.arm
        t = perf_counter()
        rows = list(self.rows.values())
        emb = 0.0
        if a == "C" or (
            a not in ("A", "B", "keyword", "noEpisodes", "structured", "lexical")
            and (key == "episode" or a == "all")
        ):
            start = perf_counter()
            v = self.index.encode([q])[0]
            self.index.vectors[q] = v
            emb = ms(start)
        if a == "C":
            import numpy as np

            if rows:
                scores = np.asarray(
                    self.index.batch([x["text"] for x in rows])
                ) @ np.asarray(v)
                rows = [rows[int(i)] for i in np.argsort(-scores, kind="stable")[:5]]
        elif a == "keyword":
            rows = sorted(rows, key=lambda x: -lexical(x["text"], q))[:5]
        elif a not in ("A", "B"):
            facts = self.repo.read(
                self.user, "semantic", clock(), None if a == "all" else [key]
            )
            ids = [] if a == "noFacts" else [r.source for r, _ in facts]
            if a == "all":
                ids.extend(
                    r.source for r, _ in self.repo.read(self.user, "episodic", clock())
                )
            elif key == "episode" and a not in ("structured", "noEpisodes"):
                if a == "lexical":
                    eps = self.repo.read(self.user, "episodic", clock())
                    ids.extend(
                        r.source
                        for r, _ in sorted(
                            eps, key=lambda p: -lexical(p[0].content, q)
                        )[:5]
                    )
                else:
                    ids.extend(
                        r.source for r, _ in rank(self.repo, self.user, q, clock(), 5)
                    )
            rows = [self.rows[i] for i in ids]
        rank_ms = ms(t)
        out = []
        count = 0
        for x in reversed(rows) if a == "B" else rows:
            size = self.index.size(json.dumps(x))
            if count + size > 384 and a != "unbounded":
                if a == "B":
                    break
                continue
            count += size
            out.append(x)
        if a == "B":
            out.reverse()
        return out, {
            "tokens": count,
            "retrieval": ms(t),
            "ranking": rank_ms,
            "embedding": emb,
            "ops": self.ops,
            "merged": self.merged,
        }


def choose(q: str, key: str, rows: list[Row]) -> str:
    available = []
    for x in rows:
        c = event(x)
        if key == "episode" and c.kind == "episodic":
            if "unfinished" in q or "book" in q:
                continue
            if "train" in q and "train" not in c.content:
                continue
            if "flight" in q and "flight" not in c.content:
                continue
            if (
                " to " in q
                and q.split(" to ")[-1].strip("?") not in c.content.split(" to ")[1]
            ):
                continue
        elif c.slot != key or c.op != "ADD":
            continue
        available.append((x["day"], int(x["id"])))
    if not available:
        return "0"
    return str((min if "earliest" in q else max)(available)[1])
