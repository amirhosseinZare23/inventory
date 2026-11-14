"""Request information (IP address, user agent) for audit rows.

Services do not receive the request object, so a middleware stores this data in a context
variable for the duration of the request. Outside a request (tests, shell, Celery) it is empty.
"""

from contextvars import ContextVar

# The default must not be a mutable object such as {}: it would be shared by every caller.
_request_meta: ContextVar[dict | None] = ContextVar("audit_request_meta", default=None)


def get_request_meta() -> dict:
    return dict(_request_meta.get() or {})


class AuditContextMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
        ip = forwarded.split(",")[0].strip() or request.META.get("REMOTE_ADDR", "")
        token = _request_meta.set(
            {"ip": ip, "user_agent": request.META.get("HTTP_USER_AGENT", "")[:200]}
        )
        try:
            return self.get_response(request)
        finally:
            _request_meta.reset(token)
