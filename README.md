# Inventory Management System

A multi-tenant inventory management backend built with Django REST Framework and PostgreSQL. Organizations manage warehouses, products, suppliers, customers, purchases, sales and stock transfers, with every stock change recorded as an immutable movement. A React frontend (Persian and English) and Nginx complete the stack.

The implementation plan is in [docs/README.md](docs/README.md).

## Requirements

- Python 3.11 in the virtualenv `~/projects/dj/dj_env`
- Docker and Docker Compose (your user must be in the `docker` group)
- Node.js 22 (only to work on the frontend outside Docker)

## First setup

```bash
cp .env.example .env          # then set a real SECRET_KEY
source ~/projects/dj/dj_env/bin/activate
pip install -r backend/requirements/development.txt
cd frontend && npm install && cd ..
```

## Running the project

| Task | Command |
|---|---|
| Daily backend work and tests | `docker compose up -d db`, then in `backend/` with `dj_env` active: `python manage.py runserver` and `pytest` |
| Daily frontend work | backend running as above, then in `frontend/`: `npm run dev` and open http://localhost:5173 |
| The whole system through Nginx | `docker compose up --build`, then open http://localhost:8080 |

URLs through Nginx:

| URL | What |
|---|---|
| http://localhost:8080/ | Frontend |
| http://localhost:8080/api/docs/ | Swagger UI |
| http://localhost:8080/api/redoc/ | ReDoc |
| http://localhost:8080/admin/ | Django Admin |

Create an admin user for a new database:

```bash
docker compose exec backend python manage.py createsuperuser
```

## Checks before every commit

```bash
# backend/
ruff check . && ruff format --check .
python manage.py makemigrations --check --dry-run
pytest
python manage.py spectacular --validate --fail-on-warn --file schema.yml

# frontend/
npm run lint && npm run typecheck && npm run i18n:check && npm run build
```

## Production

The production stack runs Gunicorn behind Nginx, with Celery worker and beat, PostgreSQL and Redis. Only Nginx publishes a port.

```bash
cp .env.production.example .env.production      # set real secrets, host and email settings
docker compose -f docker-compose.prod.yml --env-file .env.production up -d --build
docker compose -f docker-compose.prod.yml ps    # backend must become "healthy"
```

HTTPS, backups, updates and troubleshooting are described in [docs/deployment.md](docs/deployment.md).
