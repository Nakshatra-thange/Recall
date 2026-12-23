import json
import os
import re
from datetime import datetime
from pathlib import Path
from threading import RLock
from typing import Any, Literal, Protocol
from uuid import uuid4

from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, Field

from recall.memory.embedding import Encoder, Synthetic, encode

Kind = Literal["semantic", "episodic"]


class Record(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    owner: str
    kind: Kind
    slot: str
    content: str
    thread: str
    source: str
    created: datetime
    updated: datetime
    effective: datetime
    expires: datetime | None = None
    status: Literal["active", "superseded", "deleted"] = "active"
    version: int = 1
    provenance: str = "explicit"
    model: str | None = None
    meta: dict[str, str] = Field(default_factory=dict)


class Repository(Protocol):
    def read(
        self,
        user: str,
        kind: Kind,
        now: datetime,
        keys: list[str] | None = None,
        query: str = "",
        since: datetime | None = None,
        meta: dict[str, str] | None = None,
    ) -> list[tuple[Record, float]]: ...
    def write(self, user: str, item: Record) -> str: ...


def scope(user: str, kind: Kind) -> None:
    if not re.fullmatch("[a-zA-Z0-9_-]{1,80}", user) or kind not in (
        "semantic",
        "episodic",
    ):
        raise PermissionError()


def transition(user: str, r: Record, history: list[Record]) -> str:
    scope(user, r.kind)
    if r.owner != user:
        raise PermissionError()
    if history:
        prev = history[-1]
        if any(x.source == r.source for x in history) or prev.effective > r.effective:
            return "NOOP"
        if (
            prev.status == "active"
            and prev.content == r.content
            and r.status == "active"
            and (not prev.expires or prev.expires > r.effective)
        ):
            return "NOOP"
        if prev.status == "active":
            prev.status = "superseded"
            prev.updated = r.updated
    if r.status == "deleted":
        for h in history + [r]:
            h.status = "deleted"
            h.content = ""
            h.meta = {}
            h.updated = r.updated
    r.version = len(history) + 1
    history.append(r)
    return (
        "DELETE"
        if r.status == "deleted"
        else "UPDATE"
        if len(history) > 1 and history[-2].status == "superseded"
        else "ADD"
    )


def lexical(text: str, q: str) -> float:
    words = set(re.findall(r"\w+", q.lower()))
    return len(words.intersection(re.findall(r"\w+", text.lower()))) / max(
        1, len(words)
    )


class RAM:
    def __init__(self, encoder: Encoder | None = None):
        self.encoder = encoder or Synthetic()
        self.lock = RLock()
        self.rows: dict[tuple[str, str, str], list[Record]] = {}

    def write(self, user: str, item: Record) -> str:
        with self.lock:
            return transition(
                user,
                item.model_copy(deep=True),
                self.rows.setdefault((user, item.kind, item.slot), []),
            )

    def read(
        self,
        user: str,
        kind: Kind,
        now: datetime,
        keys: list[str] | None = None,
        query: str = "",
        since: datetime | None = None,
        meta: dict[str, str] | None = None,
    ) -> list[tuple[Record, float]]:
        scope(user, kind)
        v = encode(self.encoder, query) if query and kind == "episodic" else None
        with self.lock:
            out = []
            for (owner, k, key), history in self.rows.items():
                if (
                    owner != user
                    or k != kind
                    or not history
                    or (keys is not None and key not in keys)
                ):
                    continue
                x = history[-1]
                if (
                    x.status != "active"
                    or x.effective > now
                    or (x.expires and x.expires <= now)
                    or (since and x.effective < since)
                    or not (meta or {}).items() <= x.meta.items()
                ):
                    continue
                w = encode(self.encoder, x.content) if v else None
                out.append(
                    (
                        x.model_copy(deep=True),
                        sum(a * b for a, b in zip(v, w)) if v and w else 0.0,
                    )
                )
            return out


class Postgres:
    def __init__(self, test: bool = False, encoder: Encoder | None = None):
        self.encoder = encoder or Synthetic()
        self.pool: ConnectionPool[Any] = ConnectionPool(
            kwargs={
                "host": "127.0.0.1",
                "port": 55433 if test else 55432,
                "user": "postgres",
                "password": os.environ["POSTGRES_PASSWORD"],
                "dbname": "recall_test" if test else "recall",
                "connect_timeout": 2,
                "options": "-c statement_timeout=3000",
            },
            min_size=1,
            max_size=4,
            timeout=4,
            open=False,
        )
        self.pool.open(wait=True, timeout=5)
        with self.pool.connection() as c:
            c.execute((Path(__file__).parents[3] / "migrations/001.sql").read_text())

    def write(self, user: str, item: Record) -> str:
        scope(user, item.kind)
        if item.owner != user:
            raise PermissionError()
        r = item.model_copy(deep=True)
        vector = (
            encode(self.encoder, r.content)
            if r.kind == "episodic" and r.status == "active"
            else None
        )
        r.model = self.encoder.model if vector else None
        key = (user, r.kind, r.slot)
        with self.pool.connection() as c:
            c.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
                (json.dumps(key),),
            )
            history = [
                Record.model_validate(row[0])
                for row in c.execute(
                    "SELECT payload FROM memories WHERE owner=%s AND kind=%s AND slot=%s ORDER BY version FOR UPDATE",
                    key,
                )
            ]
            op = transition(user, r, history)
            if op == "NOOP":
                return op
            for h in history[:-1] if op == "DELETE" else history[-2:-1]:
                c.execute(
                    "UPDATE memories SET payload=%s,status=%s,embedding=NULL WHERE owner=%s AND id=%s",
                    (Jsonb(h.model_dump(mode="json")), h.status, user, h.id),
                )
            c.execute(
                "INSERT INTO memories(owner,kind,slot,id,version,status,effective,expires,source,payload,model,embedding) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::vector)",
                (
                    *key,
                    r.id,
                    r.version,
                    r.status,
                    r.effective,
                    r.expires,
                    r.source,
                    Jsonb(r.model_dump(mode="json")),
                    r.model,
                    json.dumps(vector) if vector else None,
                ),
            )
            return op

    def read(
        self,
        user: str,
        kind: Kind,
        now: datetime,
        keys: list[str] | None = None,
        query: str = "",
        since: datetime | None = None,
        meta: dict[str, str] | None = None,
    ) -> list[tuple[Record, float]]:
        scope(user, kind)
        vec = encode(self.encoder, query) if query and kind == "episodic" else None
        with self.pool.connection() as c:
            rows = c.execute(
                """SELECT payload, COALESCE(CASE WHEN model=%s THEN 1-(embedding <=> %s::vector) END,0) AS score
   FROM memories WHERE owner=%s AND kind=%s AND status='active' AND effective<=%s AND (expires IS NULL OR expires>%s)
   AND (%s::text[] IS NULL OR slot=ANY(%s::text[])) AND (%s::timestamptz IS NULL OR effective>=%s)
   AND payload->'meta' @> %s ORDER BY (to_tsvector('simple',payload->>'content') @@ plainto_tsquery('simple',%s)) DESC, score DESC,effective DESC LIMIT 200""",
                (
                    self.encoder.model,
                    json.dumps(vec) if vec else None,
                    user,
                    kind,
                    now,
                    now,
                    keys,
                    keys,
                    since,
                    since,
                    Jsonb(meta or {}),
                    query,
                ),
            )
            return [(Record.model_validate(x), float(y)) for x, y in rows]
