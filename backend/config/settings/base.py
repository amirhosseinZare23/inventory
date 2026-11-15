"""Settings shared by every environment.

Values that differ between machines or that are secret are read from environment
variables (or the `.env` file in the repository root) with python-decouple.
"""

from datetime import timedelta
from pathlib import Path

from celery.schedules import crontab
from decouple import Csv, config

BASE_DIR = Path(__file__).resolve().parent.parent.parent

SECRET_KEY = config("SECRET_KEY")
DEBUG = config("DEBUG", default=False, cast=bool)
ALLOWED_HOSTS = config("ALLOWED_HOSTS", default="localhost,127.0.0.1", cast=Csv())

# Requests reach Django through Nginx, which forwards the original host and scheme.
CSRF_TRUSTED_ORIGINS = config("CSRF_TRUSTED_ORIGINS", default="http://localhost:8080", cast=Csv())
USE_X_FORWARDED_HOST = True

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third-party apps
    "rest_framework",
    "django_filters",
    "corsheaders",
    "drf_spectacular",
    "drf_spectacular_sidecar",
    "rest_framework_simplejwt.token_blacklist",
    # Project apps
    "common",
    "apps.accounts",
    "apps.organizations",
    "apps.warehouses",
    "apps.products",
    "apps.suppliers",
    "apps.customers",
    "apps.inventory",
    "apps.purchases",
    "apps.sales",
    "apps.transfers",
    "apps.audit",
    "apps.reports",
    "apps.notifications",
]

AUTH_USER_MODEL = "accounts.User"

MIDDLEWARE = [
    "common.logging.RequestIdMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.audit.context.AuditContextMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": config("POSTGRES_DB"),
        "USER": config("POSTGRES_USER"),
        "PASSWORD": config("POSTGRES_PASSWORD"),
        "HOST": config("POSTGRES_HOST", default="localhost"),
        "PORT": config("POSTGRES_PORT", default="5432"),
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# Uploaded and generated files (report exports).
MEDIA_URL = "/media/"
MEDIA_ROOT = config("MEDIA_ROOT", default=str(BASE_DIR / "media"))

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Django REST Framework
REST_FRAMEWORK = {
    # JWT is first, so a missing or invalid token gives 401 with a WWW-Authenticate header.
    # Session authentication lets a logged-in admin user browse the API.
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_PAGINATION_CLASS": "common.pagination.DefaultPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    "EXCEPTION_HANDLER": "common.exceptions.api_exception_handler",
    "COERCE_DECIMAL_TO_STRING": True,
    # Limits per client. "auth" is used by login, registration and password reset, where
    # guessing passwords or flooding emails must be slowed down.
    "DEFAULT_THROTTLE_CLASSES": [
        "common.throttling.AnonRateThrottle",
        "common.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": config("THROTTLE_ANON", default="120/min"),
        "user": config("THROTTLE_USER", default="1200/min"),
        "auth": config("THROTTLE_AUTH", default="10/min"),
    },
    "DEFAULT_SCHEMA_CLASS": "common.schema.AutoSchema",
}

# Links in emails point to the frontend.
FRONTEND_URL = config("FRONTEND_URL", default="http://localhost:8080")
DEFAULT_FROM_EMAIL = config("DEFAULT_FROM_EMAIL", default="Inventory <no-reply@localhost>")
PASSWORD_RESET_TIMEOUT = 60 * 60  # one hour

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

# OpenAPI documentation (see docs/03-api-documentation.md)
API_DESCRIPTION = """
Multi-tenant inventory management: organizations, warehouses, products, stock, purchases,
sales, transfers, reports and an audit log.

## Authentication

1. `POST /api/v1/auth/token/` with your email and password returns an `access` token
   (15 minutes) and a `refresh` token (7 days).
2. Send `Authorization: Bearer <access>` with every request. In Swagger UI click
   **Authorize** and paste the access token.
3. When the access token expires, `POST /api/v1/auth/token/refresh/` returns new tokens.

## Selecting an organization

Almost every endpoint works inside one organization. Send its ID in the header
`X-Organization-ID`; Swagger UI shows an input for it on those endpoints. You must be an
active member; your role (OWNER, ADMIN, MANAGER, OPERATOR, VIEWER) decides what you may do.
Records of other organizations are answered with 404.

## Errors

Every error has the same shape:

```json
{"error": {"code": "insufficient_stock", "message": "...", "details": {}}}
```

`code` is stable and meant for programs; `message` is an English explanation.
Validation errors have `code` = `validation_error` and one list of
`{"code", "message"}` per field in `details`.

## Retrying safely

Stock adjustments and purchase receiving accept an `Idempotency-Key` header. Sending the same
request again with the same key returns the first result and changes nothing.
"""

SPECTACULAR_SETTINGS = {
    "TITLE": "Inventory Management API",
    "DESCRIPTION": API_DESCRIPTION,
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SCHEMA_PATH_PREFIX": r"/api/v1",
    "COMPONENT_SPLIT_REQUEST": True,
    "SWAGGER_UI_DIST": "SIDECAR",
    "SWAGGER_UI_FAVICON_HREF": "SIDECAR",
    "REDOC_DIST": "SIDECAR",
    "SWAGGER_UI_SETTINGS": {"persistAuthorization": True},
    "ENUM_NAME_OVERRIDES": {
        "HealthStatusEnum": ["ok", "error"],
    },
    "TAGS": [
        {"name": "System", "description": "Health and service status"},
        {"name": "Auth", "description": "Registration, tokens and passwords"},
        {"name": "Users", "description": "Current user profile"},
        {"name": "Organizations", "description": "Organizations (tenants) of the current user"},
        {"name": "Organization members", "description": "Members and their roles"},
        {"name": "Warehouses", "description": "Warehouses of the organization"},
        {"name": "Categories", "description": "Product categories (a tree)"},
        {"name": "Units", "description": "Units of measurement"},
        {"name": "Products", "description": "Products (SKUs) of the organization"},
        {"name": "Suppliers", "description": "Suppliers the organization buys from"},
        {"name": "Customers", "description": "Customers the organization sells to"},
        {"name": "Inventory", "description": "Stock balances, movements and adjustments"},
        {"name": "Purchases", "description": "Purchase orders and receiving goods"},
        {"name": "Sales", "description": "Sales orders and dispatching goods"},
        {"name": "Transfers", "description": "Stock transfers between warehouses"},
        {"name": "Audit", "description": "Activity log of the organization"},
        {"name": "Reports", "description": "Inventory, movement, purchase and sales reports"},
        {"name": "Notifications", "description": "Messages for the current user"},
    ],
}

# The frontend is served from the same origin through Nginx, so no origin is allowed
# by default. Set CORS_ALLOWED_ORIGINS only if another origin must call the API.
CORS_ALLOWED_ORIGINS = config("CORS_ALLOWED_ORIGINS", default="", cast=Csv())

# Redis and Celery
REDIS_URL = config("REDIS_URL", default="redis://localhost:6379/0")
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": REDIS_URL,
        "TIMEOUT": 300,
    }
}
CELERY_BROKER_URL = REDIS_URL
CELERY_RESULT_BACKEND = REDIS_URL
CELERY_TASK_ACKS_LATE = True  # a task is re-delivered if the worker dies while running it
CELERY_TASK_TIME_LIMIT = 10 * 60
CELERY_TASK_SOFT_TIME_LIMIT = 9 * 60
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_TIMEZONE = TIME_ZONE
CELERY_BEAT_SCHEDULE = {
    "low-stock-digest": {
        "task": "apps.notifications.tasks.send_low_stock_digest",
        "schedule": crontab(hour=7, minute=0),
    },
}

# Logging: readable lines in development, JSON in production (see production.py).
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {"request_id": {"()": "common.logging.RequestIdFilter"}},
    "formatters": {
        "plain": {"format": "%(asctime)s %(levelname)s [%(request_id)s] %(name)s: %(message)s"},
        "json": {"()": "common.logging.JsonFormatter"},
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "filters": ["request_id"],
            "formatter": "plain",
        }
    },
    "root": {"handlers": ["console"], "level": config("LOG_LEVEL", default="INFO")},
    "loggers": {
        # Request bodies are never logged; Django's request logger only writes the path.
        "django": {"handlers": ["console"], "level": "INFO", "propagate": False},
    },
}
