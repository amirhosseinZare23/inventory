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
