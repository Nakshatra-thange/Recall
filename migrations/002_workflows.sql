CREATE TABLE IF NOT EXISTS workflows(
 workflow_id text PRIMARY KEY, owner text NOT NULL, thread_id text UNIQUE NOT NULL,
 task text NOT NULL DEFAULT 'simulated_reservation', status text NOT NULL DEFAULT 'CREATED',
 stage text NOT NULL DEFAULT 'search', version bigint NOT NULL DEFAULT 0,
 approval text, itinerary text, checkpoint text, initial_input text NOT NULL,
 created timestamptz DEFAULT now(), updated timestamptz DEFAULT now(),
 UNIQUE(owner,workflow_id)
);
CREATE INDEX IF NOT EXISTS owned_tasks ON workflows(owner,status);
CREATE TABLE IF NOT EXISTS actions(
 action_id text PRIMARY KEY, workflow_id text UNIQUE NOT NULL, owner text NOT NULL,
 operation text NOT NULL DEFAULT 'SIMULATE_RESERVATION', key text UNIQUE NOT NULL,
 fingerprint text NOT NULL, approval text NOT NULL, status text NOT NULL,
 attempts integer DEFAULT 0, reference text, outcome text NOT NULL,
 created timestamptz DEFAULT now(),updated timestamptz DEFAULT now(),
 FOREIGN KEY(owner,workflow_id) REFERENCES workflows(owner,workflow_id)
);
CREATE TABLE IF NOT EXISTS simulated_receipts(
 key text PRIMARY KEY, fingerprint text NOT NULL, reference text UNIQUE NOT NULL, created timestamptz DEFAULT now()
);
CREATE TABLE IF NOT EXISTS workflow_events(
 seq bigserial PRIMARY KEY, workflow_id text REFERENCES workflows(workflow_id),
 details jsonb NOT NULL, created timestamptz DEFAULT now()
);
CREATE TABLE IF NOT EXISTS simulated_inventory(
 offer text PRIMARY KEY, price integer NOT NULL CHECK(price>0), available boolean NOT NULL
);
