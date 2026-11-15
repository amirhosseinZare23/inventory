#!/bin/sh
# Container entrypoint: wait for PostgreSQL, optionally migrate, then run the command.
# Only the web service sets RUN_MIGRATIONS=1; the Celery worker and beat do not, so
# migrations never run twice at the same time.
set -e

python - <<'PY'
import os
import sys
import time

import psycopg

for attempt in range(60):
    try:
        psycopg.connect(
            host=os.environ.get("POSTGRES_HOST", "localhost"),
            port=os.environ.get("POSTGRES_PORT", "5432"),
            dbname=os.environ["POSTGRES_DB"],
            user=os.environ["POSTGRES_USER"],
            password=os.environ["POSTGRES_PASSWORD"],
            connect_timeout=3,
        ).close()
        break
    except psycopg.OperationalError:
        print("Waiting for the database...", flush=True)
        time.sleep(1)
else:
    sys.exit("The database did not become reachable in time.")
PY

if [ "$RUN_MIGRATIONS" = "1" ]; then
    python manage.py migrate --noinput
    # Refresh the shared static volume after an upgrade.
    python manage.py collectstatic --noinput
fi

exec "$@"
