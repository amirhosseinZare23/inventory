"""Shared OpenAPI helpers used by many views."""

from drf_spectacular.openapi import AutoSchema as SpectacularAutoSchema
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter
from rest_framework import serializers


class ErrorBodySerializer(serializers.Serializer):
    code = serializers.CharField(help_text="Stable error code, translated by the frontend.")
    message = serializers.CharField(help_text="English description for developers.")
    details = serializers.DictField(help_text="Extra data, for example field errors.")


class ErrorResponseSerializer(serializers.Serializer):
    """The format of every error response of the API."""

    error = ErrorBodySerializer()


ORGANIZATION_HEADER = OpenApiParameter(
    name="X-Organization-ID",
    type=OpenApiTypes.INT,
    location=OpenApiParameter.HEADER,
    required=True,
    description="ID of the organization to work in. The user must be an active member.",
)


class AutoSchema(SpectacularAutoSchema):
    """Adds the organization header to every endpoint of an organization-scoped view."""

    def get_override_parameters(self):
        parameters = super().get_override_parameters()
        # Imported lazily: tenancy imports models, which are not ready at settings load.
        from common.tenancy import OrganizationScopedMixin

        if isinstance(self.view, OrganizationScopedMixin):
            parameters = [ORGANIZATION_HEADER, *parameters]
        return parameters


def crud_schema(name: str, serializer, *, write_roles: str):
    """Summaries and error responses for a standard organization-scoped ModelViewSet.

    Usage: @extend_schema_view(**crud_schema("product", ProductSerializer, write_roles="..."))
    """
    from drf_spectacular.utils import extend_schema

    read_errors = {401: ErrorResponseSerializer, 403: ErrorResponseSerializer}
    write_errors = {
        400: ErrorResponseSerializer,
        401: ErrorResponseSerializer,
        403: ErrorResponseSerializer,
    }
    roles = f"Roles: {write_roles}."
    return {
        "list": extend_schema(summary=f"List {name}s", responses={200: serializer, **read_errors}),
        "retrieve": extend_schema(
            summary=f"Get a {name}",
            responses={200: serializer, 404: ErrorResponseSerializer, **read_errors},
        ),
        "create": extend_schema(
            summary=f"Create a {name}",
            description=roles,
            responses={201: serializer, **write_errors},
        ),
        "update": extend_schema(
            summary=f"Replace a {name}",
            description=roles,
            responses={200: serializer, 404: ErrorResponseSerializer, **write_errors},
        ),
        "partial_update": extend_schema(
            summary=f"Update a {name}",
            description=roles,
            responses={200: serializer, 404: ErrorResponseSerializer, **write_errors},
        ),
        "destroy": extend_schema(
            summary=f"Deactivate a {name}",
            description=f"Sets `is_active` to false; nothing is removed from the database. {roles}",
            responses={204: None, 404: ErrorResponseSerializer, **write_errors},
        ),
    }


IDEMPOTENCY_HEADER = OpenApiParameter(
    name="Idempotency-Key",
    type=OpenApiTypes.STR,
    location=OpenApiParameter.HEADER,
    required=False,
    description="Optional unique string (for example a UUID), at most 64 characters. "
    "Repeating a request with the same key returns the original result and changes nothing.",
)
