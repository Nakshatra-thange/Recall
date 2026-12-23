"""Explicit scoped migration. Run with writes paused and the desired encoder online."""

import argparse
import json
import os

from recall.memory.embedding import Local, encode
from recall.memory.repository import Postgres, scope


def migrate(repo: Postgres, user: str) -> int:
    scope(user, "episodic")
    with repo.pool.connection() as c:
        rows = c.execute(
            "SELECT id, payload->>'content' FROM memories WHERE owner=%s AND kind='episodic' AND status='active' AND model IS DISTINCT FROM %s",
            (user, repo.encoder.model),
        ).fetchall()
    changes = []
    for key, content in rows:
        v = encode(repo.encoder, content)
        if v is None:
            raise ValueError("Encoder unavailable; no changes made")
        changes.append((key, v))
    with repo.pool.connection() as c:
        for key, vector in changes:
            result = c.execute(
                """UPDATE memories SET model=%s,embedding=%s::vector,
              payload=jsonb_set(payload,'{model}',to_jsonb(%s::text))
              WHERE id=%s AND owner=%s AND status='active' AND kind='episodic'""",
                (repo.encoder.model, json.dumps(vector), repo.encoder.model, key, user),
            )
            if result.rowcount != 1:
                raise RuntimeError("Memory changed during migration")
    return len(changes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--user", required=True)
    args = parser.parse_args()
    repo = Postgres(encoder=Local(os.environ["RECALL_EMBED_ID"]))
    try:
        print(migrate(repo, args.user))
    finally:
        repo.pool.close()
