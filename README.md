# Inventory Management System

A multi-tenant inventory management backend built with Django REST Framework and PostgreSQL. Organizations manage warehouses, products, suppliers, customers, purchases, sales and stock transfers. Every stock change is an immutable movement, protected by row locks so that concurrent requests can never oversell. A React frontend in Persian and English and an Nginx reverse proxy complete the stack.

## Features

- **Accounts:** registration, JWT login with refresh-token rotation and logout, profile, password change and reset by email.
- **Organizations:** one user can belong to many organizations. Five roles (owner, admin, manager, operator, viewer) are checked on the server for every action. Data of other organizations is never visible.
- **Catalog:** warehouses, categories (a tree), units, products with SKU and barcode, suppliers and customers. Records are deactivated instead of deleted.
- **Inventory engine:** balances plus an immutable movement history; adjustments with idempotency keys; stock summary and low-stock list.
- **Purchases:** draft → submitted → approved → partially received → received, with partial deliveries.
- **Sales:** draft → confirmed (stock checked) → dispatched (stock decreased).
- **Transfers:** ship from one warehouse, receive in another; cancelling an in-transit transfer returns the stock.
- **Audit log** of who did what, and reports: inventory valuation, stock movements, purchases, sales.
- **Background work (Celery + Redis):** low-stock notifications, a daily summary, Excel exports, CSV product import, Redis caching.
- **API documentation:** OpenAPI with Swagger UI and ReDoc, validated on every commit.
- **Frontend:** React + TypeScript, Persian (right-to-left, Jalali dates) and English, switchable at any time.

## Architecture

```text
Browser ── Nginx ──┬── /api/, /admin/ ──> Django + DRF (Gunicorn) ──┬── PostgreSQL
                   ├── /static/, /media/  (files)                    └── Redis ── Celery worker / beat
                   └── /  (React single-page app)
```

The backend is a modular monolith: one Django project with one app per business area (`backend/apps/`). Business rules live in `services.py`, read queries in `selectors.py`, and only `apps/inventory/services.py` changes stock.

## Quick start (development)

Requirements: Python 3.11 (virtualenv `~/projects/dj/dj_env`), Docker with Compose, Node.js 22.

```bash
cp .env.example .env                       # then set a real SECRET_KEY
source ~/projects/dj/dj_env/bin/activate
pip install -r backend/requirements/development.txt
cd frontend && npm install && cd ..

docker compose up --build                  # everything behind Nginx on http://localhost:8080
docker compose exec backend python manage.py createsuperuser
docker compose exec backend python manage.py seed_demo      # optional: 2,000 products for performance tests
docker compose exec backend python manage.py seed_grocery   # optional: Persian grocery chain sample data
```

`seed_grocery` creates the grocery chain «فروشگاه‌های زنجیره‌ای سبزینه» with three warehouses, 33 products sold by weight (kg) or by count, and a realistic history: purchases, transfers to the branches, sales, damage write-offs and low-stock products. Log in as `manager@sabzineh.example` (also `owner@`, `operator@`, `viewer@`) with the password `Grocery-Pass-2026`. The data is in `backend/apps/organizations/management/commands/data/grocery_fa.json`; edit it to make your own scenario.

| URL | What |
|---|---|
| http://localhost:8080/ | Frontend |
| http://localhost:8080/api/docs/ | Swagger UI |
| http://localhost:8080/api/redoc/ | ReDoc |
| http://localhost:8080/admin/ | Django Admin |

For daily backend work you can also run only the database and Redis (`docker compose up -d db redis`), then `python manage.py runserver` and `pytest` in `backend/`.

### Building behind a proxy

If `pip` or `npm` cannot reach their registries from inside an image build, pass an HTTP proxy:

```bash
docker build --network host \
  --build-arg HTTP_PROXY=http://127.0.0.1:2081 --build-arg HTTPS_PROXY=http://127.0.0.1:2081 \
  --build-arg REQUIREMENTS=development -t inventory-backend backend
```

## User manual

A user manual with screenshots, in Persian and English, for people who use the application:

| | PDF | Word |
|---|---|---|
| فارسی | [user-manual-fa.pdf](docs/user-manual/build/user-manual-fa.pdf) | [user-manual-fa.docx](docs/user-manual/build/user-manual-fa.docx) |
| English | [user-manual-en.pdf](docs/user-manual/build/user-manual-en.pdf) | [user-manual-en.docx](docs/user-manual/build/user-manual-en.docx) |

Inside the application, the **Tour** button in the top bar starts a guided tour of the screen in the current language; it also starts by itself on the first visit.

The sources are `docs/user-manual/{en,fa}.md`. After changing them, rebuild with `python3 scripts/build-manual.py` (needs pandoc and Google Chrome); refresh the screenshots first with `node scripts/capture-screenshots.mjs` when the interface changed.

## Checks before every commit

```bash
# backend/
ruff check . && ruff format --check .
python manage.py makemigrations --check --dry-run
pytest                                     # fails below 90% coverage
python manage.py spectacular --validate --fail-on-warn --file schema.yml

# frontend/
npm run lint && npm run typecheck && npm run i18n:check && npm run test && npm run build
```

The same checks run in GitHub Actions (`.github/workflows/ci.yml`).

## Production

```bash
cp .env.production.example .env.production      # set real secrets, host and email settings
docker compose -f docker-compose.prod.yml --env-file .env.production up -d --build
```

HTTPS, backups, updates, rollback and troubleshooting: [docs/deployment.md](docs/deployment.md).

## Documentation

| Document | Content |
|---|---|
| [docs/README.md](docs/README.md) | The step-by-step implementation plan, one commit at a time |
| [docs/01-database-design.md](docs/01-database-design.md) | Models, constraints and the ER diagram |
| [docs/02-api-design.md](docs/02-api-design.md) | Every endpoint, role and error code |
| [docs/03-api-documentation.md](docs/03-api-documentation.md) | How the OpenAPI documentation is produced |
| [docs/04-frontend-guide.md](docs/04-frontend-guide.md) | Frontend, Persian/English, the Persian glossary |
| [docs/decisions.md](docs/decisions.md) | Why things are built the way they are |
| [docs/test-scenarios.md](docs/test-scenarios.md) | The required scenarios and the tests that prove them |
| [docs/performance-notes.md](docs/performance-notes.md) | Query analysis and indexes |
| [docs/deployment.md](docs/deployment.md) | Production deployment and operations |
| [docs/postman.md](docs/postman.md) | Using the API with Postman |
| [docs/user-manual/](docs/user-manual/) | User manual sources (Persian and English) and the built PDF and DOCX files |
