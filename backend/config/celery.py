"""Celery application.

Workers run with:  celery -A config worker -l info
Scheduled tasks:   celery -A config beat -l info
"""

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")

app = Celery("inventory")
# Every setting that starts with CELERY_ in Django settings configures Celery.
app.config_from_object("django.conf:settings", namespace="CELERY")
# Finds tasks.py in every installed app.
app.autodiscover_tasks()
