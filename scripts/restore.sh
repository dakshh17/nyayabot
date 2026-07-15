#!/usr/bin/env bash
# Restores a backup produced by backup.sh. DESTRUCTIVE — run against a
# throwaway/staging database to test a restore, never blindly against prod.
#
# Usage: ./scripts/restore.sh backups/nyayabot-20260715-120000.sql.gz

set -euo pipefail

FILE="${1:-}"
if [ -z "$FILE" ] || [ ! -f "$FILE" ]; then
  echo "Usage: ./scripts/restore.sh <backup-file.sql.gz>" >&2
  exit 1
fi

URL="${MIGRATION_DATABASE_URL:-${DATABASE_URL:-}}"
if [ -z "$URL" ]; then
  echo "Set DATABASE_URL or MIGRATION_DATABASE_URL before running this." >&2
  exit 1
fi

echo "Restoring $FILE into the database at this connection string. Ctrl+C now to abort."
sleep 3

gunzip -c "$FILE" | psql "$URL"
echo "Restore complete."
