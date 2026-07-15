-- Migration 0002: jurisdiction + legal status on documents.
-- The generation prompt is being extended to report jurisdiction and
-- in-force/amended/repealed status for every citation. Without these
-- columns the model would have to infer that from raw chunk text, which
-- is exactly the kind of unsupported claim this system is built to avoid.

ALTER TABLE documents ADD COLUMN IF NOT EXISTS jurisdiction text
  CHECK (jurisdiction IN ('central', 'state', 'international') OR jurisdiction IS NULL);

ALTER TABLE documents ADD COLUMN IF NOT EXISTS jurisdiction_detail text; -- e.g. 'Gujarat', 'Supreme Court of India'

ALTER TABLE documents ADD COLUMN IF NOT EXISTS legal_status text
  CHECK (legal_status IN ('in_force', 'amended', 'repealed', 'unknown') OR legal_status IS NULL)
  DEFAULT 'unknown';

ALTER TABLE documents ADD COLUMN IF NOT EXISTS last_verified_at timestamptz;
-- When the ingester (or an admin) last confirmed legal_status was accurate.
-- Lets the prompt distinguish "confirmed in force as of last check" from
-- "status was never verified" instead of presenting both the same way.
