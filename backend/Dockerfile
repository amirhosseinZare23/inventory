# Backend image, used by both Compose files.
#   REQUIREMENTS=production (default): Gunicorn, no test tools.
#   REQUIREMENTS=development: adds pytest and ruff; docker-compose.yml runs runserver.

# --- Stage 1: build wheels for every dependency ------------------------------------------
FROM python:3.11-slim AS builder

ARG REQUIREMENTS=production
# Optional PyPI mirror for slow networks, e.g. --build-arg PIP_INDEX_URL=https://mirror/simple
ARG PIP_INDEX_URL=https://pypi.org/simple
ENV PIP_DEFAULT_TIMEOUT=120 \
    PIP_RETRIES=10 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_INDEX_URL=${PIP_INDEX_URL}

WORKDIR /build
COPY requirements/ requirements/
RUN pip wheel --wheel-dir /wheels -r requirements/${REQUIREMENTS}.txt

# --- Stage 2: the runtime image -----------------------------------------------------------
FROM python:3.11-slim

ARG REQUIREMENTS=production
# Same UID as the developer on the host, so files in mounted folders keep their owner.
ARG UID=1000

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN useradd --uid ${UID} --create-home --shell /usr/sbin/nologin app

WORKDIR /app
COPY --from=builder /wheels /wheels
COPY requirements/ requirements/
RUN pip install --no-index --find-links=/wheels -r requirements/${REQUIREMENTS}.txt \
    && rm -rf /wheels

COPY --chown=app:app . .

# Static files (admin, Swagger UI) are collected into the image. Settings need some values
# to load; these placeholders are only used for this command.
RUN SECRET_KEY=collectstatic-only \
    POSTGRES_DB=x POSTGRES_USER=x POSTGRES_PASSWORD=x \
    ALLOWED_HOSTS=localhost CSRF_TRUSTED_ORIGINS=http://localhost \
    DJANGO_SETTINGS_MODULE=config.settings.production \
    python manage.py collectstatic --noinput \
    && mkdir -p /app/media \
    && chown -R app:app /app/staticfiles /app/media \
    && chmod +x /app/entrypoint.sh

USER app
EXPOSE 8000

ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--access-logfile", "-"]
