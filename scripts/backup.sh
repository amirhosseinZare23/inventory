#!/bin/sh
# Back up the PostgreSQL database to backups/inventory-YYYYmmdd-HHMMSS.sql.gz and delete
# backups older than KEEP_DAYS (default 14).
#
#   scripts/backup.sh                                   # development stack
#   COMPOSE="docker compose -f docker-compose.prod.yml --env-file .env.production" scripts/backup.sh
set -eu

cd "$(dirname "$0")/.."
COMPOSE="${COMPOSE:-docker compose}"
KEEP_DAYS="${KEEP_DAYS:-14}"
DIR="${BACKUP_DIR:-backups}"
mkdir -p "$DIR"

FILE="$DIR/inventory-$(date +%Y%m%d-%H%M%S).sql.gz"
# pg_dump runs inside the db container, which knows the user and database names.
$COMPOSE exec -T db sh -c 'pg_dump --no-owner --clean --if-exists -U "$POSTGRES_USER" "$POSTGRES_DB"' \
    | gzip > "$FILE.partial"
mv "$FILE.partial" "$FILE"
echo "Backup written: $FILE ($(du -h "$FILE" | cut -f1))"

find "$DIR" -name 'inventory-*.sql.gz' -mtime +"$KEEP_DAYS" -print -delete
