-- Reverts 0001_add_query_logs_index.up.sql
DROP INDEX IF EXISTS idx_query_logs_user_created;
