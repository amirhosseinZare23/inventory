# Conventions

These rules apply to every commit in the plan.

## 1. Decisions already made

| Topic | Decision |
|---|---|
| Architecture | Modular monolith: one Django project, one app per domain |
| API | REST, JSON, versioned under `/api/v1/` |
| Database | PostgreSQL, one shared database, rows isolated by organization |
| Authentication | JWT (Simple JWT) with refresh-token rotation and blacklist |
| Authorization | Role per organization membership, checked on the server |
| Tenant selection | Request header `X-Organization-ID: <id>` |
| Business logic | Service functions (`services.py`); read queries in `selectors.py` when they are not trivial |
| API documentation | drf-spectacular: Swagger UI and ReDoc |
| Tests | pytest, pytest-django, factory_boy, running against PostgreSQL |
| Frontend | React + Vite + TypeScript, Persian (default) and English |
| Reverse proxy | Nginx in front of backend and frontend, in development and production |
| Deployment | Docker Compose |

Versions: Python 3.11 (the existing virtualenv at `/home/amir/projects/dj/dj_env`), Django 5.2 LTS, PostgreSQL 16 or newer, Node.js 22 LTS. `CheckConstraint(condition=...)` used in this plan needs Django 5.1 or newer.

## 2. Language rule

- English: code, comments, docstrings, commit messages, branch names, API field names, API error messages, log messages, Swagger descriptions, all Markdown documentation.
- Persian: only the values inside `frontend/src/locales/fa/*.json`.
- The API never returns Persian text. It returns stable error codes, and the frontend translates them. See [04-frontend-guide.md](04-frontend-guide.md).

## 3. Repository layout

```text
inventory/
├── CLAUDE.md
├── README.md
├── .env.example
├── .gitignore
├── docker-compose.yml            development stack
├── docker-compose.prod.yml       production stack (phase 12)
├── docs/
├── nginx/
│   ├── dev.conf
│   └── prod.conf
├── backend/
│   ├── manage.py
│   ├── pyproject.toml            ruff and pytest configuration
│   ├── schema.yml                generated OpenAPI schema (committed)
│   ├── Dockerfile
│   ├── requirements/
│   │   ├── base.txt
│   │   ├── development.txt
│   │   └── production.txt
│   ├── config/
│   │   ├── urls.py
│   │   ├── celery.py             phase 10
│   │   └── settings/
│   │       ├── base.py
│   │       ├── development.py
│   │       ├── test.py
│   │       └── production.py
│   ├── common/                   shared code with no business domain
│   │   ├── models.py             abstract base models
│   │   ├── exceptions.py         error classes and the DRF exception handler
│   │   ├── pagination.py
│   │   ├── permissions.py        role permission classes
│   │   ├── tenancy.py            organization resolution, scoped viewset mixin
│   │   └── schema.py             shared OpenAPI helpers
│   └── apps/
│       ├── accounts/
│       ├── organizations/
│       ├── warehouses/
│       ├── products/
│       ├── suppliers/
│       ├── customers/
│       ├── inventory/
│       ├── purchases/
│       ├── sales/
│       ├── transfers/
│       ├── audit/
│       ├── reports/
│       └── notifications/
└── frontend/
```

The original roadmap placed `manage.py` in the repository root. This plan moves the Django project into `backend/` because the repository also contains the frontend and Nginx.

Every app has the same internal structure. Create a file only when the app needs it.

```text
apps/<app>/
├── apps.py           name = "apps.<app>", label = "<app>"
├── models.py
├── admin.py
├── serializers.py
├── views.py
├── urls.py
├── services.py       writes and business rules
├── selectors.py      non-trivial read queries
├── filters.py        django-filter FilterSets
├── migrations/
└── tests/
    ├── factories.py
    ├── test_models.py
    ├── test_services.py
    └── test_api.py
```

## 4. Layer responsibilities

| Layer | Does | Does not |
|---|---|---|
| Model | Fields, constraints, indexes, tiny helpers | Multi-step business workflows |
| Serializer | Validate input shape, represent output | Change stock, change statuses |
| View | Authentication, permission, call serializer and service, return response | Contain business rules |
| Service | Business rules, transactions, locking, calling other services | Know about HTTP |
| Selector | Build optimized querysets for reading | Write to the database |

A plain CRUD endpoint does not need a service. Use a service when an operation has rules, touches several rows, or must be atomic.

## 5. Coding rules

Models

- `BigAutoField` primary keys (`DEFAULT_AUTO_FIELD`).
- Tenant-owned models inherit `common.models.OrganizationOwnedModel` (adds `organization`, `created_at`, `updated_at`).
- Money: `DecimalField(max_digits=14, decimal_places=2)`. Quantity: `DecimalField(max_digits=14, decimal_places=3)`.
- Protect history: foreign keys to business records use `on_delete=PROTECT`. `CASCADE` is used only from a parent document to its own lines.
- Enforce rules in the database when possible: `UniqueConstraint`, `CheckConstraint`. Give every constraint an explicit name.
- Choices are `models.TextChoices` with upper-case values (`"DRAFT"`).
- Business records are deactivated (`is_active=False`), not deleted.

API

- Timestamps are UTC ISO 8601. Decimals are JSON strings (`"12.50"`).
- List endpoints are paginated: `?page=`, `?page_size=` (default 20, maximum 100).
- Filtering uses query parameters via django-filter. Search uses `?search=`. Sorting uses `?ordering=`.
- An object from another organization is answered with `404`, never `403`, so IDs cannot be probed.
- State-changing actions on documents are `POST /<resource>/{id}/<action>/`.

Errors: one format for every error, produced by `common.exceptions.api_exception_handler`.

```json
{
  "error": {
    "code": "insufficient_stock",
    "message": "Not enough stock for product BRG-001 in warehouse WH-001.",
    "details": {"product": 10, "warehouse": 1, "available": "4.000", "requested": "10.000"}
  }
}
```

For validation errors `code` is `validation_error` and `details` maps each field to a list of `{"code", "message"}` objects.

| HTTP status | When |
|---|---|
| 400 | Invalid input, missing `X-Organization-ID` |
| 401 | Missing or invalid token |
| 403 | Authenticated but role is not allowed, or not a member of the organization |
| 404 | Not found, or belongs to another organization |
| 409 | Business conflict: invalid status transition, insufficient stock, record in use |

Business errors are exception classes in `common/exceptions.py` (for example `InsufficientStockError`, `InvalidStateError`) that inherit one `BusinessError` base carrying `code`, `message`, `details` and `status_code`.

Tests

- Tests live next to the app in `tests/`. One factory per model in `tests/factories.py`.
- Name tests after the rule: `test_operator_cannot_add_member`, `test_receive_increases_stock`.
- Every endpoint gets at least: a success test, an unauthenticated test, a wrong-role test and a cross-organization test.
- Service tests call the service directly. API tests use DRF's `APIClient`.

## 6. Git workflow

Branches

```text
main        released versions only (tags v1.0.0, v2.0.0, v3.0.0)
develop     integration branch, always passing
feature/*   one branch per phase
```

Per phase

```bash
git checkout develop
git checkout -b feature/inventory

# one commit at a time, following the phase file

git checkout develop
git merge --no-ff feature/inventory -m "merge: phase 5 inventory engine"
git branch -d feature/inventory
```

Release (after phases 5, 9 and 12)

```bash
git checkout main
git merge --no-ff develop -m "release: v1.0.0"
git tag -a v1.0.0 -m "Core inventory management"
git checkout develop
```

Commit messages follow Conventional Commits: `<type>(<scope>): <summary>`.

| Type | Use for |
|---|---|
| `feat` | New behaviour |
| `fix` | Bug fix |
| `test` | Tests only |
| `docs` | Documentation only |
| `refactor` | Code change without behaviour change |
| `perf` | Performance |
| `chore` | Tooling, dependencies, configuration |
| `ci` | CI pipeline |

The scope is the app or area: `accounts`, `inventory`, `frontend`, `nginx`, `docker`, `api`. Frontend commits always use the `frontend` scope. Use the exact messages given in the phase files so the history matches the plan.

## 7. Standard checks

Run these before every commit. A commit is done only when all of them pass.

Backend commits (from `backend/`, database container running):

```bash
source /home/amir/projects/dj/dj_env/bin/activate
ruff check .
ruff format --check .
python manage.py makemigrations --check --dry-run
pytest
python manage.py spectacular --validate --fail-on-warn --file schema.yml
```

`pytest` and `ruff` are configured in commit 1.5 and `spectacular` in commit 1.7. Before that, use `python manage.py check`.

If `schema.yml` changed, commit it together with the code. The frontend generates its TypeScript types from this file.

Frontend commits (from `frontend/`):

```bash
npm run lint
npm run typecheck
npm run i18n:check
npm run build
```

## 8. Definition of done for a commit

- The "Rules" of the commit hold and each rule is covered by a test.
- Standard checks pass.
- New endpoints appear in Swagger UI with a summary, a tag, request and response schemas and their error responses.
- No user-visible string is hard-coded in the frontend; both `fa` and `en` have the key.
- You can explain every line of the diff. If you cannot, ask Claude Code to explain it before approving.
