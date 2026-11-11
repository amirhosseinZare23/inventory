from .base import *  # noqa: F403

DEBUG = False

# A fast hasher keeps tests that create many users quick. Never use it elsewhere.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
