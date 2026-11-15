#!/bin/sh
# Restore a backup made by backup.sh.
#
#   scripts/restore.sh backups/inventory-20261115-120000.sql.gz            # into the app database
#   TARGET_DB=restore_check scripts/restore.sh backups/inventory-....sql.gz # into a scratch database
#
# Restoring into the app database replaces its data: stop backend, worker and beat first.
set -eu

FILE="${1:?Usage: scripts/restore.sh <backup.sql.gz>}"
cd "$(dirname "$0")/.."
COMPOSE="${COMPOSE:-docker compose}"

if [ -n "${TARGET_DB:-}" ]; then
    $COMPOSE exec -T db sh -c "dropdb --if-exists -U \"\$POSTGRES_USER\" $TARGET_DB && createdb -U \"\$POSTGRES_USER\" $TARGET_DB"
    DB_EXPR="$TARGET_DB"
else
    DB_EXPR='$POSTGRES_DB'
fi

gunzip -c "$FILE" | $COMPOSE exec -T db sh -c "psql --quiet -v ON_ERROR_STOP=1 -U \"\$POSTGRES_USER\" $DB_EXPR" > /dev/null
echo "Restored $FILE into ${TARGET_DB:-the application database}."
