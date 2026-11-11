# Phase 1 — Foundation

Goal: a running skeleton. Django connected to PostgreSQL, a custom user model, test tooling, Swagger UI, a frontend shell that switches between Persian and English, and Nginx in front of everything.

Branch: `feature/foundation` (created from `develop`).

Result at the end of the phase: `docker compose up` and open `http://localhost:8080` for the UI, `http://localhost:8080/api/docs/` for Swagger and `http://localhost:8080/admin/` for Django Admin.

---

### Commit 1.1 — `chore(backend): add requirements files`

Why: dependencies are declared in files, not installed by memory. Anyone (including CI and Docker) can rebuild the same environment from them.

Changes

- `backend/requirements/base.txt`

  ```text
  Django>=5.2,<5.3
  djangorestframework
  djangorestframework-simplejwt
  django-filter
  drf-spectacular
  drf-spectacular-sidecar
  django-cors-headers
  psycopg[binary]
  python-decouple
  ```

- `backend/requirements/development.txt`

  ```text
  -r base.txt
  pytest
  pytest-django
  pytest-cov
  factory-boy
  ruff
  ```

- `backend/requirements/production.txt`

  ```text
  -r base.txt
  gunicorn
  ```

Steps

The project uses the existing virtualenv at `/home/amir/projects/dj/dj_env` (Python 3.11). It already contains `Django 5.2.1`, `djangorestframework 3.16.1`, `django-filter 25.2` and `celery 5.5.3`, which pip will keep.

```bash
source /home/amir/projects/dj/dj_env/bin/activate
cd /home/amir/projects/dj/inventory/backend
pip install -r requirements/development.txt
pip freeze | grep -i -E "django|rest|filter|spectacular|cors|psycopg|decouple|pytest|factory|ruff|gunicorn"
```

After installing, edit the three files and pin each listed package to the exact version that `pip freeze` shows (`djangorestframework==3.16.1`). Pin only the packages you listed, not their dependencies.

Rules

- No virtualenv is created inside the repository.
- `dj_env` is shared with other projects (it contains ROS, Gazebo and MoveIt packages). Never run `pip freeze > requirements/...`: it would copy all of those into this project. Never uninstall or upgrade packages this project does not list.
- Adding a dependency later always means: add the pinned line to the right requirements file, run `pip install -r requirements/development.txt`, commit the file with the code that uses it.
- `Pillow` from the original roadmap is not installed: no part of this plan stores images.

Verify

```bash
which python                    # /home/amir/projects/dj/dj_env/bin/python
python --version                # Python 3.11.x
python -m django --version      # 5.2.x
pip check
```

`pip check` may report problems in the unrelated ROS packages. That is acceptable; only problems that mention a package from `requirements/` must be fixed.

The Docker images (commit 1.10 and phase 12) build their own clean environment from the same requirements files, so the shared packages never reach them. That is also how CI tests the project.

---

### Commit 1.2 — `chore(backend): create Django project with split settings`

Why: development, test and production need different settings. Secrets come from environment variables so they never enter Git.

Changes

- `django-admin startproject config .` inside `backend/`.
- Replace `config/settings.py` with the package `config/settings/`:
  - `base.py`: everything shared. Reads `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS` with `python-decouple`. `LANGUAGE_CODE = "en-us"`, `TIME_ZONE = "UTC"`, `USE_TZ = True`, `DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"`.
  - `development.py`: `from .base import *`, `DEBUG = True`, console email backend.
  - `test.py`: `from .base import *`, fast password hasher (`MD5PasswordHasher`), in-memory email backend.
  - `production.py`: `from .base import *`, `DEBUG = False`. Completed in phase 12.
- `manage.py`, `config/wsgi.py`, `config/asgi.py`: default `DJANGO_SETTINGS_MODULE` is `config.settings.development`.
- Empty packages `backend/apps/__init__.py` and `backend/common/__init__.py`.
- `.env.example` in the repository root with every variable and safe example values. Copy it to `.env`.

  ```text
  SECRET_KEY=change-me
  DEBUG=True
  ALLOWED_HOSTS=localhost,127.0.0.1
  POSTGRES_DB=inventory
  POSTGRES_USER=inventory
  POSTGRES_PASSWORD=inventory
  POSTGRES_HOST=localhost
  POSTGRES_PORT=5432
  ```

Rules

- No secret has a default value in `base.py`. A missing `SECRET_KEY` must fail loudly at startup.
- `python-decouple` searches parent directories, so the single `.env` in the repository root serves both Django and Docker Compose.

Verify

```bash
python manage.py check
python manage.py runserver      # http://127.0.0.1:8000 shows the Django welcome page
```

Do not run `migrate` yet. The custom user model must exist before the first migration (commit 1.4).

---

### Commit 1.3 — `chore(docker): add PostgreSQL service and connect Django`

Why: the project uses PostgreSQL features (row locks, partial unique constraints) that SQLite does not have, so development and tests use PostgreSQL from the first day.

Changes

- `docker-compose.yml` with one service:

  ```yaml
  services:
    db:
      image: postgres:16
      environment:
        POSTGRES_DB: ${POSTGRES_DB}
        POSTGRES_USER: ${POSTGRES_USER}
        POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
      ports:
        - "5432:5432"
      volumes:
        - postgres_data:/var/lib/postgresql/data
      healthcheck:
        test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER} -d ${POSTGRES_DB}"]
        interval: 5s
        timeout: 3s
        retries: 10

  volumes:
    postgres_data:
  ```

- `config/settings/base.py`: `DATABASES["default"]` uses `django.db.backends.postgresql` with the `POSTGRES_*` variables.

Verify

```bash
docker compose up -d db
docker compose ps                               # db is healthy
python manage.py check --database default       # no issues
```

If port 5432 is already used on your machine, change the left side of the port mapping and `POSTGRES_PORT`.

---

### Commit 1.4 — `feat(accounts): add custom user model with email login`

Why: Django strongly recommends defining a custom user model before the first migration. Changing it later is painful. This project logs in by email, not username.

Changes

- `apps/accounts/` app (`python manage.py startapp accounts apps/accounts`, then set `name = "apps.accounts"` in `apps.py`).
- `apps/accounts/models.py`: `User` as defined in `docs/01-database-design.md`, and `UserManager` with `create_user` and `create_superuser`.
- `apps/accounts/admin.py`: a `UserAdmin` adapted to email login (list, search, fieldsets, add form).
- `config/settings/base.py`: add `apps.accounts` to `INSTALLED_APPS`, set `AUTH_USER_MODEL = "accounts.User"`.
- First migration: `apps/accounts/migrations/0001_initial.py`.

Rules

- Email is normalized to lower case in the manager and in `save()`.
- Uniqueness is case-insensitive: `UniqueConstraint(Lower("email"), name="accounts_user_email_ci_unique")`.
- `create_user` without an email raises `ValueError`. Passwords are stored with `set_password`.
- `create_superuser` sets `is_staff=True` and `is_superuser=True`.

Verify

```bash
python manage.py makemigrations accounts
python manage.py migrate
python manage.py createsuperuser        # asks for email, not username
python manage.py runserver              # log in at http://127.0.0.1:8000/admin/
```

---

### Commit 1.5 — `test: configure pytest, factories and ruff`

Why: from now on every commit ships with tests, and one command checks style. Setting this up early makes testing a habit instead of a final chore.

Changes

- `backend/pyproject.toml`

  ```toml
  [tool.pytest.ini_options]
  DJANGO_SETTINGS_MODULE = "config.settings.test"
  python_files = ["test_*.py"]
  addopts = "-ra --strict-markers"

  [tool.ruff]
  line-length = 100
  target-version = "py311"
  extend-exclude = ["migrations"]

  [tool.ruff.lint]
  select = ["E", "F", "I", "B", "UP", "DJ"]
  ```

- `backend/conftest.py`: fixtures `api_client` (DRF `APIClient`), `user`, and `auth_client` (a client authenticated with `force_authenticate`).
- `apps/accounts/tests/factories.py`: `UserFactory`.
- `apps/accounts/tests/test_models.py`.

Tests

- `test_create_user_normalizes_email_to_lowercase`
- `test_create_user_without_email_raises`
- `test_password_is_hashed`
- `test_email_is_unique_case_insensitive` (expects `IntegrityError`)
- `test_create_superuser_sets_staff_flags`

Verify

```bash
pytest                   # 5 passed
ruff check .
ruff format --check .
```

Learn: `pytest-django` creates a separate test database (`test_inventory`) and rolls back each test. Tests marked `@pytest.mark.django_db` may use the database.

---

### Commit 1.6 — `feat(api): add DRF configuration, error format, pagination and health check`

Why: these shared pieces define how every later endpoint behaves. Deciding the error format now means the frontend can rely on it everywhere.

Changes

- `config/settings/base.py`: add `rest_framework`, `django_filters`, `corsheaders` to `INSTALLED_APPS`; `REST_FRAMEWORK` with default permission `IsAuthenticated`, default pagination class, filter backends (`DjangoFilterBackend`, `SearchFilter`, `OrderingFilter`), exception handler, `COERCE_DECIMAL_TO_STRING = True`.
- `common/exceptions.py`: `BusinessError` base class (`code`, `message`, `details`, `status_code`) and `api_exception_handler` that converts DRF exceptions, Django `Http404` / `PermissionDenied` and `BusinessError` to the error format in `docs/00-conventions.md`.
- `common/pagination.py`: `DefaultPagination` (`page_size=20`, `page_size_query_param="page_size"`, `max_page_size=100`).
- `common/views.py`: `HealthView` at `GET /api/health/`, no authentication, runs `SELECT 1`.
- `config/urls.py`: `api/health/`, and an empty `api/v1/` include (`config/api_urls.py`) where apps will register their routes.

Rules

- Unknown exceptions are not swallowed: in development they still produce Django's debug page; in production they become `500 server_error`.
- Validation errors use `exc.get_full_details()` so every field error has a `code` and a `message`.

Tests (`common/tests/test_exceptions.py`, `common/tests/test_health.py`)

- `test_health_returns_ok_without_authentication`
- `test_validation_error_format`
- `test_not_authenticated_format` (401, code `not_authenticated`)
- `test_not_found_format`
- `test_business_error_format` (uses a tiny test-only view that raises a `BusinessError`)

Verify

```bash
pytest
curl -s http://127.0.0.1:8000/api/health/
# {"status":"ok","database":"ok"}
```

---

### Commit 1.7 — `docs(api): add OpenAPI schema with Swagger UI and ReDoc`

Why: the API documentation is generated from the code, so it starts with the first endpoint and grows with every commit. Read `docs/03-api-documentation.md` first.

Changes

- `config/settings/base.py`: `drf_spectacular`, `drf_spectacular_sidecar` in `INSTALLED_APPS`; `DEFAULT_SCHEMA_CLASS`; `SPECTACULAR_SETTINGS` as in `docs/03-api-documentation.md`.
- `config/urls.py`: `api/schema/`, `api/docs/`, `api/redoc/`.
- `common/schema.py`: `ErrorResponseSerializer`.
- `common/views.py`: document `HealthView` with `@extend_schema` (tag `System`, `auth=[]`, response serializer).
- `backend/schema.yml`: generated file, committed.

Tests (`common/tests/test_schema.py`)

- `test_schema_endpoint_returns_200`
- `test_swagger_ui_returns_200`
- `test_schema_generation_has_no_warnings` (calls the `spectacular` management command with `--validate --fail-on-warn`)

Verify

```bash
python manage.py spectacular --validate --fail-on-warn --file schema.yml
python manage.py runserver
# open http://127.0.0.1:8000/api/docs/  -> "System" section with GET /api/health/, "Try it out" works
# open http://127.0.0.1:8000/api/redoc/
```

From this commit on, the full list of standard checks in `docs/00-conventions.md` applies.

---

### Commit 1.8 — [FE] `chore(frontend): scaffold React app with Vite, TypeScript and Tailwind`

Why: the frontend skeleton is created early so each backend phase can be seen in a browser. Read `docs/04-frontend-guide.md` first.

Changes

- `frontend/` created with `npm create vite@latest frontend -- --template react-ts`.
- Dependencies: `react-router-dom`, `@tanstack/react-query`, `axios`, `react-hook-form`, `zod`, `@hookform/resolvers`, `tailwindcss` (with its Vite plugin), `vazirmatn`. Dev dependency: `openapi-typescript`.
- `package.json` scripts: `dev`, `build`, `lint`, `typecheck` (`tsc --noEmit`), `gen:api`.
- `vite.config.ts`: dev proxy `/api` -> `http://127.0.0.1:8000`, `server.host: true`.
- `src/app/router.tsx` with one placeholder home page, `src/app/providers.tsx` with `QueryClientProvider`.
- `src/api/client.ts`: Axios instance with `baseURL: "/api/v1"`.
- The home page calls `/api/health/` and shows the result.
- `src/api/schema.d.ts` generated by `npm run gen:api`.

Verify

```bash
cd frontend
npm install
npm run dev          # http://localhost:5173 shows the API health status (backend must be running)
npm run lint && npm run typecheck && npm run build
```

---

### Commit 1.9 — [FE] `feat(frontend): add Persian and English with RTL switching and app layout`

Why: bilingual support affects every component, so it is built before any real screen.

Changes

- Dependencies: `i18next`, `react-i18next`.
- `src/i18n/index.ts`: resources for `fa` and `en`, default and fallback language `fa`, language read from and saved to `localStorage`.
- `src/locales/fa/common.json`, `src/locales/en/common.json`, and `errors.json` in both with the codes from `docs/02-api-design.md` section 12.
- `src/app/layout/`: `AppLayout` (sidebar + header), `LanguageSwitcher`.
- A hook that sets `<html lang>` and `<html dir>` when the language changes.
- Vazirmatn as the font for `fa`, system font for `en`.
- `src/lib/format.ts`: `formatNumber`, `formatMoney`, `formatDate`, `toEnglishDigits`.
- `scripts/check-i18n.mjs` and the `i18n:check` npm script.

Rules

- Default language is Persian with `dir="rtl"`.
- Switching language changes text, direction, font, digits and calendar without a page reload.
- Only logical Tailwind utilities are used (see the guide).
- All Persian words come from the glossary in `docs/04-frontend-guide.md`.

Verify

```bash
npm run i18n:check       # passes; remove one key from en/common.json and it fails
npm run dev
```

In the browser: the page opens in Persian, right-to-left. The switcher changes it to English, left-to-right. Reloading keeps the chosen language. A sample number and date on the home page change digits and calendar.

---

### Commit 1.10 — `chore(nginx): run backend, frontend and Nginx with Docker Compose`

Why: in production the browser talks only to Nginx, which forwards API requests to Django and serves the frontend. Using the same shape in development removes CORS problems and surprises at deployment time.

```text
Browser -> Nginx :8080 -> /api/, /admin/, /static/  -> backend:8000  (Django runserver)
                       -> everything else           -> frontend:5173 (Vite dev server)
```

Changes

- `backend/Dockerfile`: `python:3.11-slim` (same version as `dj_env`), installs `requirements/development.txt` (the file is chosen by a build argument so phase 12 can reuse the Dockerfile), runs `python manage.py runserver 0.0.0.0:8000`.
- `backend/.dockerignore`, `frontend/.dockerignore`.
- `frontend/Dockerfile.dev`: `node:22-slim`, `npm ci`, `npm run dev -- --host`.
- `nginx/dev.conf`:

  ```nginx
  upstream backend  { server backend:8000; }
  upstream frontend { server frontend:5173; }

  server {
      listen 80;
      client_max_body_size 10m;

      proxy_set_header Host              $http_host;
      proxy_set_header X-Real-IP         $remote_addr;
      proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
      proxy_set_header X-Forwarded-Proto $scheme;

      location /api/    { proxy_pass http://backend; }
      location /admin/  { proxy_pass http://backend; }
      location /static/ { proxy_pass http://backend; }

      location / {
          proxy_pass http://frontend;
          proxy_http_version 1.1;
          proxy_set_header Upgrade    $http_upgrade;
          proxy_set_header Connection "upgrade";
      }
  }
  ```

- `docker-compose.yml`: add services
  - `backend`: builds `backend/`, mounts `./backend:/app`, `env_file: .env`, overrides `POSTGRES_HOST=db`, depends on `db` being healthy, command runs `migrate` then `runserver`.
  - `frontend`: builds `frontend/Dockerfile.dev`, mounts `./frontend:/app` and an anonymous volume for `/app/node_modules`.
  - `nginx`: `nginx:stable-alpine`, mounts `nginx/dev.conf` as `/etc/nginx/conf.d/default.conf`, publishes `8080:80`, depends on `backend` and `frontend`.
- `frontend/vite.config.ts`: the `/api` proxy target is read from an environment variable (default `http://127.0.0.1:8000`, `http://backend:8000` in Compose); `server.hmr.clientPort` is `8080` in Compose so hot reload works through Nginx.
- `config/settings/base.py`: `CSRF_TRUSTED_ORIGINS` read from the environment (`http://localhost:8080`), `USE_X_FORWARDED_HOST = True`.
- `.env.example`: add `CSRF_TRUSTED_ORIGINS`, and `localhost:8080` handling notes.
- `README.md`: a "Running the project" section with both ways of working (below).

Two ways of working, both documented in `README.md`

| Task | Command |
|---|---|
| Daily backend work and tests | `docker compose up -d db`, `source /home/amir/projects/dj/dj_env/bin/activate`, then `python manage.py runserver` and `pytest` |
| See the whole system through Nginx | `docker compose up --build`, then open `http://localhost:8080` |

Verify

```bash
docker compose up --build
curl -s http://localhost:8080/api/health/          # {"status":"ok","database":"ok"}
```

In the browser:

- `http://localhost:8080/` shows the frontend in Persian; editing a component hot-reloads.
- `http://localhost:8080/api/docs/` shows Swagger UI, and "Try it out" on the health endpoint calls `localhost:8080`.
- `http://localhost:8080/admin/` logs in with the superuser. Create one with `docker compose exec backend python manage.py createsuperuser` if the database volume is new.

---

## Finish the phase

```bash
cd backend && pytest && ruff check . && cd ..
git checkout develop
git merge --no-ff feature/foundation -m "merge: phase 1 foundation"
```
