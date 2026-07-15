-- Migration 0001: add the index getHistory needs.
-- query_logs.getHistory filters WHERE user_id = $1 ORDER BY created_at DESC
-- with no supporting index — a full table scan once this has real data.
CREATE INDEX IF NOT EXISTS idx_query_logs_user_created
  ON query_logs(user_id, created_at DESC);
