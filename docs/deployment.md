# Deployment Guide

How to run the Inventory Management System in production with Docker Compose.

## 1. Architecture

```text
                Internet
                   |
            web (Nginx) :80 / :443
        /          |             \
  built SPA   /api/, /admin/    /static/, /media/
               |                 (shared volumes)
          backend (Gunicorn) :8000
           /           \
      db (PostgreSQL)  redis --- worker (Celery), beat (Celery)
```

- Only the `web` service publishes ports. PostgreSQL, Redis and Gunicorn are reachable only inside the Compose network.
- The `web` image contains the built frontend and the Nginx configuration.
- The `backend` image is used for three services: `backend` (Gunicorn), `worker` and `beat`.

## 2. Nginx configuration

| File | Used for |
|---|---|
| `nginx/prod.conf` | Plain HTTP. Built into the `web` image. Use it for a local production test, or behind a load balancer that terminates TLS. |
| `nginx/prod-tls.conf.template` | HTTPS on the server itself. Mounted at `/etc/nginx/templates/default.conf.template`; the Nginx image replaces `${SERVER_NAME}` when it starts and the result replaces `prod.conf`. |
| `nginx/snippets/*.conf` | Parts shared by both: proxy settings, security headers, the locations. |

What the configuration does:

- `/api/` and `/admin/` go to Gunicorn with the original host, client IP and scheme.
- `/static/` and `/media/` are served from shared volumes by Nginx directly.
- Hashed frontend assets (`/assets/...`) are cached for a year; `index.html` is never cached, so a new release is picked up immediately.
- Every other path returns `index.html`, so reloading a client-side route such as `/sales/12` works.
- Swagger UI and ReDoc assets come from `/static/` (drf-spectacular-sidecar), so the documentation needs no external CDN.

## 3. HTTPS with Let's Encrypt

1. Point the domain's DNS `A` record to the server.
2. Start the stack once with plain HTTP (`prod.conf`), so port 80 answers.
3. Get a certificate with certbot in webroot mode:

   ```bash
   docker run --rm \
     -v certbot-www:/var/www/certbot \
     -v letsencrypt:/etc/letsencrypt \
     certbot/certbot certonly --webroot -w /var/www/certbot \
     -d inventory.example.com --email you@example.com --agree-tos --no-eff-email
   ```

4. Switch `web` to the TLS template (see `docker-compose.prod.yml`, section "HTTPS"), set `SERVER_NAME` and restart `web`.
5. Renew automatically, for example daily from cron:

   ```bash
   docker run --rm -v certbot-www:/var/www/certbot -v letsencrypt:/etc/letsencrypt \
     certbot/certbot renew --quiet && docker compose -f docker-compose.prod.yml exec web nginx -s reload
   ```

## 4. Logs, request IDs and error monitoring

- Every service logs to standard output; read the logs with `docker compose -f docker-compose.prod.yml logs -f backend` (or `worker`, `beat`, `web`).
- In production Django writes one JSON object per line: `time`, `level`, `logger`, `message`, `request_id`.
- Nginx creates a unique ID for every request (`$request_id`), writes it in its access log and passes it to Django as `X-Request-ID`. Django adds it to its log lines and returns it in the `X-Request-ID` response header. When a user reports an error, ask for that header (browser developer tools → Network) and search the logs for it.
- Request bodies are never logged, so passwords and tokens do not end up in logs.
- Set `SENTRY_DSN` to send errors from Django and Celery to Sentry. Personal data is not sent (`send_default_pii=False`).

## 5. Backups

```bash
# Daily backup at 02:30, keeping 14 days (crontab -e on the server):
30 2 * * * cd /srv/inventory && COMPOSE="docker compose -f docker-compose.prod.yml --env-file .env.production" scripts/backup.sh >> backups/backup.log 2>&1
```

- Backups are compressed SQL dumps in `backups/` (ignored by Git). Copy them to another machine or object storage as well; a backup on the same disk does not survive a disk failure.
- Media files (exports, imports) live in the `media` volume. Exports can be regenerated, so they are not part of the database backup.

### Restore test

A backup that has never been restored is not a backup. Restore into a scratch database regularly:

```bash
TARGET_DB=restore_check scripts/restore.sh backups/inventory-YYYYmmdd-HHMMSS.sql.gz
docker compose exec -T db psql -U inventory -d restore_check -c "select count(*) from inventory_stockmovement"
docker compose exec -T db dropdb -U inventory restore_check
```

Tested on 2026-11-15 with the development database: 12,006 movements, 2,004 products and 3 users were identical after the restore.

### Full restore

```bash
docker compose -f docker-compose.prod.yml stop backend worker beat
COMPOSE="docker compose -f docker-compose.prod.yml --env-file .env.production" scripts/restore.sh backups/<file>.sql.gz
docker compose -f docker-compose.prod.yml start backend worker beat
```

## 6. Continuous integration

`.github/workflows/ci.yml` runs on every push and pull request to `develop` and `main`:

| Job | Checks |
|---|---|
| Backend | ruff, migrations up to date, pytest with the 90% coverage threshold (against PostgreSQL and Redis service containers), OpenAPI schema valid and identical to the committed `schema.yml` |
| Frontend | generated API types identical to the committed `schema.d.ts`, ESLint, TypeScript, translation check, Vitest, production build |
| Docker | both production images build (runs after the other two pass) |

Protect the branches on GitHub so nothing is merged without a green pipeline: **Settings → Branches → Add branch ruleset** for `main` and `develop`:

- Require a pull request before merging.
- Require status checks to pass: `Backend (lint, tests, API schema)`, `Frontend (types, lint, i18n, tests, build)`, `Production images build`.
- Block force pushes.
