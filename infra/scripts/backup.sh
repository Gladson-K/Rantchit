#!/usr/bin/env bash
set -euo pipefail

# Dump PostgreSQL, gzip, keep 14 days. Run from cron on the host:
#   15 3 * * * /opt/rantchit/infra/scripts/backup.sh >> /var/log/rantchit-backup.log 2>&1

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
set -a
# shellcheck disable=SC1091
. "$ROOT/.env"
set +a

OUT="${BACKUP_DIR:-/var/backups/rantchit}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$OUT"

docker compose --env-file "$ROOT/.env" -f "$ROOT/infra/docker-compose.prod.yml" \
  exec -T postgres pg_dump -U "${POSTGRES_USER:-rantchit}" "${POSTGRES_DB:-rantchit}" \
  | gzip -9 > "$OUT/rantchit-$STAMP.sql.gz"

find "$OUT" -name 'rantchit-*.sql.gz' -mtime +14 -delete
echo "backup written: $OUT/rantchit-$STAMP.sql.gz"
