"""Throttle classes that keep the API working when the cache (Redis) is down.

DRF stores request counters in the cache. If Redis is unavailable the original classes
raise, which would turn every request into a 500 error. Rate limiting is a protection, not a
core feature, so these classes allow the request and log a warning instead ("fail open").
"""

import logging

from rest_framework import throttling

logger = logging.getLogger(__name__)


class _FailOpenMixin:
    def allow_request(self, request, view):
        try:
            return super().allow_request(request, view)
        except Exception:  # noqa: BLE001 - any cache failure
            logger.warning("Throttle cache unavailable; request allowed.", exc_info=True)
            return True


class AnonRateThrottle(_FailOpenMixin, throttling.AnonRateThrottle):
    pass


class UserRateThrottle(_FailOpenMixin, throttling.UserRateThrottle):
    pass


class ScopedRateThrottle(_FailOpenMixin, throttling.ScopedRateThrottle):
    pass
