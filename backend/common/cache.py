"""Small helpers around Django's cache (Redis in development and production).

Rules:
- Every key contains the organization ID. A key without it could show one tenant's data
  to another.
- Stock balances, movements and anything used to decide whether stock is available are
  never cached: they must always be exact.
- Redis being down must not break the API: errors are treated as a cache miss.
"""

import hashlib
import logging

from django.core.cache import cache
from django.db import transaction

logger = logging.getLogger(__name__)


def org_key(organization_id: int, name: str, *parts) -> str:
    suffix = ":".join(str(p) for p in parts)
    return f"org:{organization_id}:{name}" + (f":{suffix}" if suffix else "")


def query_hash(query_string: str) -> str:
    return hashlib.sha256(query_string.encode()).hexdigest()[:16]


def safe_get(key):
    try:
        return cache.get(key)
    except Exception:  # noqa: BLE001 - a broken cache is a miss
        logger.warning("Cache read failed for %s", key, exc_info=True)
        return None


def safe_set(key, value, timeout=None) -> None:
    try:
        cache.set(key, value, timeout)
    except Exception:  # noqa: BLE001
        logger.warning("Cache write failed for %s", key, exc_info=True)


def get_version(organization_id: int, name: str) -> int:
    return safe_get(org_key(organization_id, name, "version")) or 1


def bump_version_on_commit(organization_id: int, name: str) -> None:
    """Invalidate every cached entry of `name` for one organization, after the commit.

    Instead of finding and deleting keys, the version stored in the key changes, so the old
    entries are simply never read again and expire on their own.
    """

    def bump():
        key = org_key(organization_id, name, "version")
        safe_set(key, get_version(organization_id, name) + 1, None)

    transaction.on_commit(bump)
