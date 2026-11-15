"""Production settings. Every value that differs per server comes from the environment."""

from decouple import Csv, config

from .base import *  # noqa: F403

DEBUG = False

# Hosts and origins must be set explicitly; there are no permissive defaults here.
ALLOWED_HOSTS = config("ALLOWED_HOSTS", cast=Csv())
CSRF_TRUSTED_ORIGINS = config("CSRF_TRUSTED_ORIGINS", cast=Csv())
# The frontend is served from the same origin by Nginx, so no other origin is allowed.
CORS_ALLOWED_ORIGINS = config("CORS_ALLOWED_ORIGINS", default="", cast=Csv())

# HTTPS. Nginx terminates TLS and tells Django the original scheme.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = config("SECURE_SSL_REDIRECT", default=True, cast=bool)
# Cookies only over HTTPS. SECURE_COOKIES=False is only for a local test over plain HTTP.
SESSION_COOKIE_SECURE = config("SECURE_COOKIES", default=True, cast=bool)
CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE
SECURE_HSTS_SECONDS = config("SECURE_HSTS_SECONDS", default=60 * 60 * 24 * 30, cast=int)
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = False
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

# The health check is called by Docker over plain HTTP inside the network.
SECURE_REDIRECT_EXEMPT = [r"^api/health/$"]

# Static files are collected into the image and served by Nginx from a shared volume.
STATIC_ROOT = config("STATIC_ROOT", default=str(BASE_DIR / "staticfiles"))  # noqa: F405
MEDIA_ROOT = config("MEDIA_ROOT", default=str(BASE_DIR / "media"))  # noqa: F405

# Real email in production (SMTP settings from the environment).
EMAIL_BACKEND = config("EMAIL_BACKEND", default="django.core.mail.backends.smtp.EmailBackend")
EMAIL_HOST = config("EMAIL_HOST", default="localhost")
EMAIL_PORT = config("EMAIL_PORT", default=587, cast=int)
EMAIL_HOST_USER = config("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = config("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = config("EMAIL_USE_TLS", default=True, cast=bool)

# JSON logs to standard output; Docker collects them.
LOGGING["handlers"]["console"]["formatter"] = "json"  # noqa: F405

# Error monitoring. Enabled only when SENTRY_DSN is set.
SENTRY_DSN = config("SENTRY_DSN", default="")
if SENTRY_DSN:
    import sentry_sdk
    from sentry_sdk.integrations.celery import CeleryIntegration
    from sentry_sdk.integrations.django import DjangoIntegration

    sentry_sdk.init(
        dsn=SENTRY_DSN,
        integrations=[DjangoIntegration(), CeleryIntegration()],
        environment=config("SENTRY_ENVIRONMENT", default="production"),
        traces_sample_rate=config("SENTRY_TRACES_SAMPLE_RATE", default=0.0, cast=float),
        send_default_pii=False,  # no user emails, IPs or request bodies
    )
