-- Reverts 0002_document_jurisdiction_and_status.up.sql
ALTER TABLE documents DROP COLUMN IF EXISTS jurisdiction;
ALTER TABLE documents DROP COLUMN IF EXISTS jurisdiction_detail;
ALTER TABLE documents DROP COLUMN IF EXISTS legal_status;
ALTER TABLE documents DROP COLUMN IF EXISTS last_verified_at;
