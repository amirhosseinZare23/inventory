"""Multi-tenancy: which organization a request belongs to, and keeping data inside it.

The client selects an organization with the header `X-Organization-ID: <id>`. The server
never trusts it on its own: the user must have an active membership in that organization.

Use `OrganizationScopedViewSet` (or `OrganizationScopedMixin` with a generic view) for every
endpoint that works with tenant-owned data. It makes isolation the default:

- `get_queryset()` only returns rows of the current organization, so another
  organization's ID gives 404 for retrieve, update and delete;
- `perform_create()` sets the organization from the request, never from the body;
- the serializer context contains the organization, which
  `OrganizationScopedSerializerMixin` uses to restrict related IDs.
"""

from rest_framework import exceptions, viewsets
from rest_framework.permissions import IsAuthenticated

from apps.organizations.models import Membership
from common.exceptions import OrganizationRequiredError
from common.permissions import OrganizationRolePermission

ORGANIZATION_HEADER = "X-Organization-ID"


def resolve_membership(request) -> Membership:
    raw = request.headers.get(ORGANIZATION_HEADER, "").strip()
    if not raw.isdigit():
        raise OrganizationRequiredError()
    membership = (
        Membership.objects.select_related("organization")
        .filter(
            user=request.user,
            organization_id=int(raw),
            is_active=True,
            organization__is_active=True,
        )
        .first()
    )
    if membership is None:
        # Same answer for "not a member" and "no such organization".
        raise exceptions.PermissionDenied()
    return membership


class OrganizationScopedMixin:
    permission_classes = [IsAuthenticated, OrganizationRolePermission]

    def get_queryset(self):
        queryset = super().get_queryset()
        if getattr(self, "swagger_fake_view", False):  # schema generation has no request user
            return queryset.none()
        return queryset.filter(organization=self.request.organization)

    def perform_create(self, serializer):
        serializer.save(organization=self.request.organization)

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["organization"] = getattr(self.request, "organization", None)
        return context


class OrganizationScopedViewSet(OrganizationScopedMixin, viewsets.ModelViewSet):
    pass


class SoftDeleteMixin:
    """DELETE deactivates the record instead of removing it.

    Business records (products, warehouses, suppliers, customers) are referenced by
    historical documents, so they are kept and marked `is_active = False`.
    """

    def perform_destroy(self, instance):
        if instance.is_active:
            instance.is_active = False
            instance.save(update_fields=["is_active", "updated_at"])
