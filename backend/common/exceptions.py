"""Error classes and the single error format of the API.

Every error response has this shape:

    {"error": {"code": "...", "message": "...", "details": {...}}}

Business rules raise a subclass of `BusinessError`. The frontend translates `code`;
`message` is an English fallback for developers and API clients.
"""

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler


class BusinessError(Exception):
    """Base class for errors that come from business rules, not from bad input."""

    code = "business_error"
    message = "The operation is not allowed."
    status_code = status.HTTP_409_CONFLICT

    def __init__(self, message=None, *, code=None, details=None, status_code=None):
        self.message = message or self.message
        self.code = code or self.code
        self.details = details or {}
        if status_code is not None:
            self.status_code = status_code
        super().__init__(self.message)


class OrganizationRequiredError(BusinessError):
    code = "organization_required"
    message = "The X-Organization-ID header is required."
    status_code = status.HTTP_400_BAD_REQUEST


class InvalidStateError(BusinessError):
    code = "invalid_state"
    message = "This action is not allowed in the current status."


class InsufficientStockError(BusinessError):
    code = "insufficient_stock"
    message = "Not enough stock."


class InvalidOperationError(BusinessError):
    """A service received input that breaks a business rule (wrong organization, inactive
    product, zero quantity...). Reported like a validation error, with a specific code."""

    code = "invalid_operation"
    message = "The operation is not valid."
    status_code = status.HTTP_400_BAD_REQUEST


class LastOwnerError(BusinessError):
    code = "last_owner"
    message = "The organization must keep at least one active owner."


class InUseError(BusinessError):
    code = "in_use"
    message = "The record is used by other records and cannot be deleted."


class ImmutableRecordError(Exception):
    """Raised when code tries to modify a record that is append-only."""


def _error_response(code, message, details, http_status, headers=None):
    body = {"error": {"code": code, "message": message, "details": details or {}}}
    return Response(body, status=http_status, headers=headers)


def _validation_details(data):
    """Convert DRF's full error details to {field: [{"code", "message"}]}."""
    if isinstance(data, list):
        return {"non_field_errors": [_item(e) for e in data]}
    details = {}
    for field, errors in data.items():
        if isinstance(errors, dict):
            details[field] = _validation_details(errors)
        elif (
            isinstance(errors, list)
            and errors
            and isinstance(errors[0], dict)
            and ("code" not in errors[0])
        ):
            # Nested list serializer: one dict of errors per item.
            details[field] = [_validation_details(e) if e else {} for e in errors]
        elif isinstance(errors, list):
            details[field] = [_item(e) for e in errors]
        else:
            details[field] = [_item(errors)]
    return details


def _item(error):
    if isinstance(error, dict) and "code" in error:
        return {"code": error["code"], "message": str(error["message"])}
    return {"code": "invalid", "message": str(error)}


def api_exception_handler(exc, context):
    if isinstance(exc, BusinessError):
        return _error_response(exc.code, exc.message, exc.details, exc.status_code)

    if isinstance(exc, Http404):
        exc = exceptions.NotFound()
    elif isinstance(exc, DjangoPermissionDenied):
        exc = exceptions.PermissionDenied()

    response = drf_exception_handler(exc, context)
    if response is None:
        # Unknown exception: let Django handle it (debug page in development, 500 otherwise).
        return None

    headers = {
        k: v for k, v in response.headers.items() if k in ("WWW-Authenticate", "Retry-After")
    }

    if isinstance(exc, exceptions.ValidationError):
        details = _validation_details(exc.get_full_details())
        return _error_response(
            "validation_error", "Invalid input.", details, response.status_code, headers
        )

    code = exc.get_codes() if hasattr(exc, "get_codes") else "error"
    if not isinstance(code, str):
        code = "error"
    if isinstance(exc, exceptions.NotAuthenticated | exceptions.AuthenticationFailed):
        code = "not_authenticated"
    message = str(exc.detail) if hasattr(exc, "detail") else str(exc)
    details = {}
    if isinstance(exc, exceptions.Throttled) and exc.wait is not None:
        details = {"wait_seconds": int(exc.wait)}
    return _error_response(code, message, details, response.status_code, headers)
