-- NyayaBot schema
-- Run as a privileged migration user, never as the app's runtime role.

CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- Users -----------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  email         text UNIQUE NOT NULL,
  password_hash text NOT NULL,
  role          text NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'admin')),
  created_at    timestamptz NOT NULL DEFAULT now()
);

-- Refresh tokens, stored server-side so they can be revoked individually --
CREATE TABLE IF NOT EXISTS refresh_tokens (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id     uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  token_hash  text NOT NULL,
  expires_at  timestamptz NOT NULL,
  revoked_at  timestamptz,
  created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_refresh_tokens_user ON refresh_tokens(user_id);

-- Source documents (acts, judgments, amendments) -------------------------
CREATE TABLE IF NOT EXISTS documents (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  title         text NOT NULL,
  source_type   text NOT NULL CHECK (source_type IN ('act', 'judgment', 'amendment', 'other')),
  source_url    text,
  jurisdiction  text CHECK (jurisdiction IN ('central', 'state', 'international') OR jurisdiction IS NULL),
  jurisdiction_detail text, -- e.g. 'Gujarat', 'Supreme Court of India'
  legal_status  text CHECK (legal_status IN ('in_force', 'amended', 'repealed', 'unknown') OR legal_status IS NULL) DEFAULT 'unknown',
  last_verified_at timestamptz,
  ingested_at   timestamptz NOT NULL DEFAULT now()
);
-- (Also captured as migrations/0002_document_jurisdiction_and_status for existing DBs.)

-- Chunks, split along section boundaries, not fixed size ------------------
CREATE TABLE IF NOT EXISTS chunks (
  id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  document_id    uuid NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  section_label  text,
  content        text NOT NULL,
  parent_chunk_id uuid REFERENCES chunks(id),
  created_at     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_chunks_document ON chunks(document_id);

-- Embeddings, versioned so re-embedding never breaks old data -------------
CREATE TABLE IF NOT EXISTS embeddings (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  chunk_id         uuid NOT NULL REFERENCES chunks(id) ON DELETE CASCADE,
  embedding_model  text NOT NULL,
  embedding_version int NOT NULL DEFAULT 1,
  vector           vector(768) NOT NULL,
  created_at       timestamptz NOT NULL DEFAULT now(),
  UNIQUE (chunk_id, embedding_model, embedding_version)
);
CREATE INDEX IF NOT EXISTS idx_embeddings_vector
  ON embeddings USING ivfflat (vector vector_cosine_ops) WITH (lists = 100);

-- Query log, for grounding audits and abuse detection ----------------------
CREATE TABLE IF NOT EXISTS query_logs (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id       uuid REFERENCES users(id) ON DELETE SET NULL,
  query_text    text NOT NULL,
  answer_text   text,
  retrieved_chunk_ids uuid[] NOT NULL DEFAULT '{}',
  cited_chunk_ids     uuid[] NOT NULL DEFAULT '{}',
  grounded      boolean NOT NULL DEFAULT true,
  created_at    timestamptz NOT NULL DEFAULT now()
);

-- Safe to run against an already-migrated database: adds the column only
-- if it's missing, so this schema file stays idempotent across versions.
ALTER TABLE query_logs ADD COLUMN IF NOT EXISTS answer_text text;

-- getHistory filters WHERE user_id = $1 ORDER BY created_at DESC — needs
-- this composite index or it's a full table scan under real usage.
-- (Also captured as migrations/0001_add_query_logs_index for existing DBs.)
CREATE INDEX IF NOT EXISTS idx_query_logs_user_created
  ON query_logs(user_id, created_at DESC);

-- Least-privilege runtime role ---------------------------------------------
-- Run these separately as a superuser, once, during environment setup:
--
-- CREATE ROLE nyayabot_app WITH LOGIN PASSWORD 'changeme';
-- GRANT CONNECT ON DATABASE nyayabot TO nyayabot_app;
-- GRANT USAGE ON SCHEMA public TO nyayabot_app;
-- GRANT SELECT, INSERT, UPDATE ON
--   users, refresh_tokens, documents, chunks, embeddings, query_logs
--   TO nyayabot_app;
-- GRANT DELETE ON refresh_tokens TO nyayabot_app;
-- -- No DROP, no TRUNCATE, no schema-altering rights for the app role.
