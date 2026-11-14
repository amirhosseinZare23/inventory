from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import viewsets

from apps.audit.filters import AuditLogFilter
from apps.audit.models import AuditLog
from apps.audit.serializers import AuditLogSerializer
from common.permissions import ADMIN_UP
from common.schema import ErrorResponseSerializer
from common.tenancy import OrganizationScopedMixin

ERRORS = {401: ErrorResponseSerializer, 403: ErrorResponseSerializer}


@extend_schema_view(
    list=extend_schema(
        summary="List audit log entries",
        description="Who did what, newest first. Roles: OWNER, ADMIN.",
        responses={200: AuditLogSerializer, **ERRORS},
    ),
    retrieve=extend_schema(
        summary="Get an audit log entry",
        responses={200: AuditLogSerializer, 404: ErrorResponseSerializer, **ERRORS},
    ),
)
@extend_schema(tags=["Audit"])
class AuditLogViewSet(OrganizationScopedMixin, viewsets.ReadOnlyModelViewSet):
    queryset = AuditLog.objects.select_related("actor").order_by("-created_at", "-id")
    serializer_class = AuditLogSerializer
    role_map = {"default": ADMIN_UP}
    filterset_class = AuditLogFilter
    ordering_fields = ["created_at"]
    lookup_value_regex = r"\d+"
