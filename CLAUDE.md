# Inventory Management System

Multi-tenant inventory backend (Django REST Framework + PostgreSQL) with a small React frontend, served behind Nginx. The backend is the main goal of this project; the frontend exists to exercise the API.

The owner of this repository is learning backend development. The plan in `docs/` is the source of truth. Work through it one commit at a time.

## How to work in this repository

1. Before implementing anything, read `docs/00-conventions.md` and the phase file that contains the requested commit (for example `docs/phases/phase-05-inventory.md`).
2. Implement exactly one commit from the plan per request. Do not start the next commit on your own.
3. Write the tests listed for that commit together with the code.
4. Run the standard checks from `docs/00-conventions.md` (section "Standard checks") and the commit's own "Verify" steps. Show the real output.
5. Explain what you changed and why in a few short paragraphs. The owner is a beginner on the backend: name the Django/DRF concept each change uses.
6. Wait for the owner's approval, then commit with the exact commit message from the plan. Never commit failing tests.
7. If the plan is wrong or ambiguous, say so and propose a fix to the plan file before writing code.

## Hard rules

- Language: all code, comments, commit messages, API fields, API error messages, logs and documentation are in English. Persian appears only in the frontend translation files (`frontend/src/locales/fa/`).
- The frontend never contains a hard-coded user-visible string. Every string goes through i18n and must exist in both `fa` and `en`.
- Stock quantities change only through `apps/inventory/services.py`. No other code writes to `InventoryBalance` or creates `StockMovement` rows.
- Every tenant-owned queryset is filtered by `request.organization`. Related IDs received from the client are validated against the same organization.
- Every endpoint is documented with drf-spectacular. `python manage.py spectacular --validate --fail-on-warn` must pass.
- Use `Decimal` for money and quantities. Never `float`.
- A model change always ships with its migration in the same commit.

## Layout

```text
backend/    Django project (config/, apps/, common/, requirements/)
frontend/   React + Vite + TypeScript
nginx/      Nginx configuration (development and production)
docs/       Plan, design references and per-phase commit instructions
```

## Python environment

- The project uses an existing virtualenv at `/home/amir/projects/dj/dj_env` (Python 3.11). Do not create a new virtualenv inside the repository.
- Activate it before any backend command: `source /home/amir/projects/dj/dj_env/bin/activate`. Without activating, call `/home/amir/projects/dj/dj_env/bin/python` directly.
- The env is shared with other projects (it contains ROS/Gazebo packages). Install only what `backend/requirements/*.txt` lists. Never run `pip uninstall` or `pip install --upgrade` on packages this project does not list.
- Target Python 3.11 everywhere: ruff `target-version = "py311"`, Docker images `python:3.11-slim`.

## Network

- Direct downloads from PyPI time out on this machine. Route pip, npm and Docker builds through the local HTTP proxy `http://127.0.0.1:2081` (Nekoray).
- Host: `HTTP_PROXY=http://127.0.0.1:2081 HTTPS_PROXY=http://127.0.0.1:2081 pip install ...` (same for `npm install`).
- Images: `docker build --network host --build-arg HTTP_PROXY=http://127.0.0.1:2081 --build-arg HTTPS_PROXY=http://127.0.0.1:2081 -t inventory-backend backend`, then `docker compose up -d` without `--build`.

## Common commands

```bash
# Backend (from backend/, dj_env active)
python manage.py runserver
pytest
ruff check . && ruff format --check .
python manage.py spectacular --validate --fail-on-warn --file schema.yml

# Frontend (from frontend/)
npm run dev
npm run lint && npm run typecheck && npm run i18n:check

# Whole stack through Nginx: http://localhost:8080
docker compose up --build
```
