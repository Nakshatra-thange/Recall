CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS memories (
 owner text NOT NULL, kind text NOT NULL CHECK(kind IN ('semantic','episodic')),
 slot text NOT NULL, id uuid PRIMARY KEY, version integer NOT NULL CHECK(version>0),
 status text NOT NULL CHECK(status IN ('active','superseded','deleted')),
 effective timestamptz NOT NULL, expires timestamptz, source text NOT NULL,
 payload jsonb NOT NULL, model text, embedding vector(384),
 UNIQUE(owner,kind,slot,version), UNIQUE(owner,kind,slot,source)
);
CREATE UNIQUE INDEX IF NOT EXISTS current_slot ON memories(owner,kind,slot) WHERE status='active';
CREATE INDEX IF NOT EXISTS recent ON memories(owner,kind,effective DESC);
CREATE INDEX IF NOT EXISTS words ON memories USING gin(to_tsvector('simple',payload->>'content'));
