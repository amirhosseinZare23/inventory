"""Recording audit rows.

Call `record(...)` inside the same transaction as the change it describes: if the change
is rolled back, so is its audit row. Never pass passwords or tokens in `changes`.
"""

from decimal import Decimal

from django.db import models

from apps.audit.context import get_request_meta
from apps.audit.models import AuditLog


def _json_value(value):
    if isinstance(value, models.Model):
        return value.pk
    if isinstance(value, Decimal):
        return str(value)
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value


def snapshot(instance: models.Model, fields: list[str]) -> dict:
    """The current values of `fields`, converted to JSON-friendly values."""
    return {name: _json_value(getattr(instance, name)) for name in fields}


def diff(before: dict, after: dict) -> dict:
    """Only the fields that changed: {"before": {...}, "after": {...}}."""
    changed = [key for key in after if before.get(key) != after.get(key)]
    return {
        "before": {key: before.get(key) for key in changed},
        "after": {key: after[key] for key in changed},
    }


def record(
    *, organization, actor, action: str, resource: models.Model, changes=None, metadata=None
):
    return AuditLog.objects.create(
        organization=organization,
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        action=action,
        resource_type=resource._meta.model_name,
        resource_id=resource.pk,
        changes=changes or {},
        metadata={**get_request_meta(), **(metadata or {})},
    )
