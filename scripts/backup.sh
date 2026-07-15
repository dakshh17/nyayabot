#!/usr/bin/env bash
# Dumps the database to backups/, timestamped. Requires DATABASE_URL (or
# MIGRATION_DATABASE_URL for a privileged connection) to be set.
#
# Usage: ./scripts/backup.sh
# Restore with: ./scripts/restore.sh backups/<file>.sql.gz

set -euo pipefail

URL="${MIGRATION_DATABASE_URL:-${DATABASE_URL:-}}"
if [ -z "$URL" ]; then
  echo "Set DATABASE_URL or MIGRATION_DATABASE_URL before running this." >&2
  exit 1
fi

mkdir -p backups
FILE="backups/nyayabot-$(date +%Y%m%d-%H%M%S).sql.gz"

pg_dump "$URL" | gzip > "$FILE"
echo "Backup written to $FILE"
