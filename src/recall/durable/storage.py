import hashlib
import json
import os
from time import perf_counter
from typing import Any
from uuid import uuid4

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import (
    ChannelVersions,
    Checkpoint,
    CheckpointMetadata,
    CheckpointTuple,
)
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg import AsyncConnection
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

Data = dict[str, Any]
DB = AsyncConnection[Data]


def uid() -> str:
    return uuid4().hex


def digest(data: object) -> str:
    return hashlib.sha256(
        json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


async def connect(test: bool) -> DB:
    return await AsyncConnection.connect(
        host="127.0.0.1",
        port=55433 if test else 55432,
        dbname="recall_test" if test else "recall",
        user="postgres",
        password=os.environ["POSTGRES_PASSWORD"],
        autocommit=True,
        row_factory=dict_row,
        prepare_threshold=0,
        connect_timeout=3,
        options="-c statement_timeout=5000",
    )


async def one(db: DB, sql: str, *args: Any) -> Data:
    row = await (await db.execute(sql, args)).fetchone()
    return row or {}


class Saver(AsyncPostgresSaver):
    def __init__(self, db: DB):
        super().__init__(db)
        self.writes: list[float] = []
        self.reads: list[float] = []

    async def aput(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: ChannelVersions,
    ) -> RunnableConfig:
        start = perf_counter()
        result = await super().aput(config, checkpoint, metadata, new_versions)
        self.writes.append((perf_counter() - start) * 1000)
        return result

    async def aget_tuple(self, config: RunnableConfig) -> CheckpointTuple | None:
        start = perf_counter()
        result = await super().aget_tuple(config)
        self.reads.append((perf_counter() - start) * 1000)
        return result


class Run:
    def __init__(
        self,
        db: DB,
        w: Data,
        session: str,
        test: bool,
        fault: str = "",
        crash: str = "",
    ):
        self.db = db
        self.w = w
        self.session = session
        self.test = test
        self.fault = fault
        self.crash = crash
        self.request = uid()
        self.steps = 0

    def hit(self, point: str) -> None:
        if self.test and self.crash == point:
            os._exit(73)

    async def log(self, **event: Any) -> None:
        details = dict(
            session_id=self.session,
            thread_id=self.w["thread_id"],
            workflow_id=self.w["workflow_id"],
            request_id=self.request,
            **event,
        )
        await self.db.execute(
            "INSERT INTO workflow_events(workflow_id,details) VALUES(%s,%s)",
            (self.w["workflow_id"], Jsonb(details)),
        )

    async def action(self) -> Data:
        return await one(
            self.db,
            "SELECT * FROM actions WHERE workflow_id=%s AND owner=%s",
            self.w["workflow_id"],
            self.w["owner"],
        )

    async def receipt(self, key: str) -> Data:
        return await one(self.db, "SELECT * FROM simulated_receipts WHERE key=%s", key)

    async def settle(self, a: Data, recovery: bool = False) -> Data:
        key = a["key"]
        receipt = await self.receipt(key)
        if receipt and receipt["fingerprint"] != a["fingerprint"]:
            raise ValueError("receipt mismatch")
        if receipt:
            status = "COMPLETED"
            outcome = "verified simulated receipt"
        elif a["status"] == "FAILED" or self.fault == "permanent":
            status = "FAILED"
            outcome = "permanent refusal"
        else:
            status = "RECONCILING"
            outcome = "unresolved: hold for review"
        ref = receipt.get("reference")
        await self.db.execute(
            "UPDATE actions SET status=%s,outcome=%s,reference=%s,updated=now() WHERE key=%s",
            (status, outcome, ref, key),
        )
        await self.log(
            action_id=a["action_id"],
            key_hash=digest(key)[:12],
            attempt=a["attempts"],
            reconciliation=outcome,
            recovery=recovery,
        )
        if receipt:
            self.hit("after_success")
        return {"status": status, "reference": ref, "message": outcome, "approval": {}}

    async def dispatch(self, p: Data) -> Data:
        wid = self.w["workflow_id"]
        existing = await self.action()
        if existing:
            if existing["approval"] != p["approval_id"]:
                raise ValueError("conflicting intent")
            if existing["status"] != "READY":
                return await self.settle(existing, True)
        else:
            self.hit("before_ledger")
            key = digest([wid, p["approval_id"], p["fingerprint"]])
            await self.db.execute(
                """INSERT INTO actions(action_id,workflow_id,owner,key,fingerprint,approval,status,outcome)
    VALUES(%s,%s,%s,%s,%s,%s,'READY','reserved')""",
                (uid(), wid, self.w["owner"], key, p["fingerprint"], p["approval_id"]),
            )
            self.hit("after_ledger")
        self.hit("before_provider")
        for attempt in range(2):
            a = await one(
                self.db,
                """UPDATE actions SET attempts=attempts+1,status='SENT',updated=now(),outcome='dispatch uncertain'
    WHERE workflow_id=%s AND status='READY' AND attempts<2 RETURNING *""",
                wid,
            )
            if not a:
                raise ValueError("dispatch blocked")
            key = a["key"]
            await self.log(
                action_id=a["action_id"],
                attempt=a["attempts"],
                key_hash=digest(key)[:12],
            )
            if self.fault in ("transient", "timeout_before") and attempt == 0:
                if await self.receipt(key):
                    return await self.settle(a, True)
                await self.db.execute(
                    "UPDATE actions SET status='READY',outcome='confirmed absent' WHERE key=%s",
                    (key,),
                )
                continue
            if self.fault not in ("permanent", "unknown"):
                # Independent commit models a provider outside the local transaction.
                async with await connect(self.test) as provider:
                    await provider.execute(
                        "INSERT INTO simulated_receipts(key,fingerprint,reference) VALUES(%s,%s,%s) ON CONFLICT(key) DO NOTHING",
                        (key, a["fingerprint"], "SIM-" + uid()),
                    )
                self.hit("after_provider")
            return await self.settle(a, self.fault == "timeout_after")
        raise RuntimeError("retry exhausted")
