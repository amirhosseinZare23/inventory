# Phase 12 — Production Deployment

Goal: the application runs in production mode with Docker Compose: Gunicorn behind Nginx, the built frontend served as static files, HTTPS, logging, health checks, backups and a CI pipeline.

Branch: `feature/deployment`.

```text
                Internet
                   |
              Nginx :80 / :443
        /          |            \
  SPA files   /api/, /admin/   /static/, /media/
  (built)          |            (shared volumes)
              Gunicorn :8000
              /         \
        PostgreSQL      Redis --- Celery worker, Celery beat
```

---

### Commit 12.1 — `chore(docker): add production images for backend and frontend`

Changes

- `backend/Dockerfile`: multi-stage; build argument selects `requirements/production.txt`; runs as a non-root user; `collectstatic` at build time; default command `gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 3 --access-logfile -`.
- `backend/entrypoint.sh`: waits for the database, runs `migrate --noinput` when `RUN_MIGRATIONS=1`, then executes the command.
- `frontend/Dockerfile`: stage 1 `node` runs `npm ci && npm run build`; stage 2 `nginx:stable-alpine` copies `dist/` and `nginx/prod.conf`.
- `config/settings/production.py`: `STATIC_ROOT`, `MEDIA_ROOT`, database and Redis from the environment, `DEBUG = False`.
- `requirements/production.txt`: `gunicorn` is already there; add `sentry-sdk` for commit 12.4.

Rules

- Images contain no `.env` file and no secrets. Configuration comes from the environment at run time.
- Only the backend service with `RUN_MIGRATIONS=1` runs migrations; the worker and beat do not.

Verify

```bash
docker build -t inventory-backend --build-arg REQUIREMENTS=production backend
docker build -t inventory-web -f frontend/Dockerfile .
```

---

### Commit 12.2 — `chore(nginx): add production Nginx configuration`

Changes

- `nginx/prod.conf`:
  - `location /api/` and `location /admin/` proxied to `backend:8000` with the same proxy headers as development.
  - `location /static/` and `location /media/` served from shared volumes with `alias`, long cache headers for static files.
  - `location /` serves the built frontend with `try_files $uri /index.html` so client-side routes work on reload; hashed assets cached for a long time, `index.html` not cached.
  - `gzip` for text types; `client_max_body_size 10m`; `server_tokens off`.
  - Security headers: `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`.
  - A port 80 server that redirects to HTTPS, and a 443 server with certificate paths, both enabled by a documented switch so the stack can also be tested locally over HTTP.
- `docs/deployment.md` (started here): how to obtain a certificate with Let's Encrypt (certbot) and where the files are mounted.

Rules

- Swagger UI assets come from `/static/` (sidecar), so the documentation works in production without external requests.
- Gunicorn is never exposed directly; only Nginx publishes ports.

---

### Commit 12.3 — `chore(docker): add production Compose stack`

Changes

- `docker-compose.prod.yml`: services `db`, `redis`, `backend`, `worker`, `beat`, `web` (Nginx + frontend build). Named volumes for database data, static files and media. `restart: unless-stopped`. Health checks for `db`, `redis` and `backend` (calls `/api/health/`). No published ports except `web`.
- `.env.production.example`: every variable with placeholders and a comment.
- `README.md`: a "Production" section.

Verify (local production test over HTTP)

```bash
cp .env.production.example .env.production      # fill in values
docker compose -f docker-compose.prod.yml --env-file .env.production up --build -d
docker compose -f docker-compose.prod.yml ps    # all healthy
curl -s http://localhost/api/health/
```

In the browser: the UI loads and switches language; reloading a deep link such as `/products` works; `/api/docs/` loads with styles; `/admin/` loads with styles; a low-stock notification arrives (the worker is running).

---

### Commit 12.4 — `feat(ops): add structured logging, error monitoring and backups`

Changes

- `LOGGING` in production settings: JSON lines to standard output with level, logger, message, request id.
- `common/middleware.py`: assigns a request id (uses `X-Request-ID` from Nginx when present), puts it in log records and in the response header. `nginx/prod.conf` passes `$request_id`.
- Sentry initialized when `SENTRY_DSN` is set (Django and Celery integrations); no-op otherwise.
- `scripts/backup.sh`: `pg_dump` to a dated, compressed file and removal of backups older than N days; `scripts/restore.sh`.
- `docs/deployment.md`: backup schedule with cron and a tested restore procedure.

Rules: logs never contain passwords, tokens or full request bodies. A backup that has never been restored is not a backup: restore one into a scratch database and note it in the document.

Tests

- `test_response_has_request_id_header`
- `test_request_id_is_reused_from_incoming_header`

---

### Commit 12.5 — `ci: add GitHub Actions pipeline`

Changes

- `.github/workflows/ci.yml`, running on pushes and pull requests to `develop` and `main`:
  - Job `backend`: PostgreSQL and Redis service containers; install `requirements/development.txt`; `ruff check`, `ruff format --check`, `makemigrations --check --dry-run`, `pytest`, `spectacular --validate --fail-on-warn --file schema.yml`, then `git diff --exit-code schema.yml` so an outdated committed schema fails the build.
  - Job `frontend`: `npm ci`, `npm run gen:api` followed by `git diff --exit-code src/api/schema.d.ts`, `lint`, `typecheck`, `i18n:check`, `test`, `build`.
  - Job `docker`: builds both production images.
- Branch protection on `main` and `develop` requiring the pipeline to pass (configured on GitHub; described in `docs/deployment.md`).

Verify: push the branch and open a pull request to `develop`. All jobs are green. Break a test on purpose in a throwaway commit and see the pipeline fail.

---

### Commit 12.6 — `docs: add deployment guide and finalize README`

Changes

- `docs/deployment.md` completed: server requirements, first deployment step by step, environment variables table, HTTPS setup, creating the first superuser, updating to a new version (pull, build, migrate, restart), rollback, backups, where to look when something fails (which logs).
- `README.md` finalized: what the project is, feature list, architecture diagram, quick start for development, links to Swagger, the plan and the deployment guide, and screenshots of the UI in Persian and English.
- `docs/README.md`: all boxes of the progress checklist ticked.

---

## Finish the phase and release v3.0.0

```bash
git checkout develop
git merge --no-ff feature/deployment -m "merge: phase 12 deployment"
git checkout main
git merge --no-ff develop -m "release: v3.0.0"
git tag -a v3.0.0 -m "Production features"
git push origin main develop --tags
```

## Deployment checklist

- [ ] `DEBUG` is false and `SECRET_KEY` is unique to production
- [ ] `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` contain only the real domain
- [ ] `python manage.py check --deploy` has no unexplained warnings
- [ ] HTTPS works and HTTP redirects to it
- [ ] Database and Redis are not reachable from the internet
- [ ] Migrations ran; a superuser exists
- [ ] Static files, Swagger UI and the admin load with styles
- [ ] Worker and beat are running; a test notification arrives
- [ ] A backup was taken and restored successfully once
- [ ] Errors reach the monitoring service
- [ ] CI is green on `main`
