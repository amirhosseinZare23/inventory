from django.db.models import OuterRef, Subquery
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import mixins, status, viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from apps.organizations.models import Membership, Organization, Role
from apps.organizations.serializers import OrganizationSerializer
from apps.organizations.services import create_organization, update_organization
from common.schema import ErrorResponseSerializer

ERRORS = {400: ErrorResponseSerializer, 401: ErrorResponseSerializer, 404: ErrorResponseSerializer}


@extend_schema_view(
    list=extend_schema(summary="List my organizations"),
    create=extend_schema(
        summary="Create an organization",
        description="The creator becomes the OWNER of the new organization.",
        responses={201: OrganizationSerializer, **ERRORS},
    ),
    retrieve=extend_schema(
        summary="Get an organization", responses={200: OrganizationSerializer, **ERRORS}
    ),
    partial_update=extend_schema(
        summary="Rename an organization",
        description="Roles: OWNER, ADMIN.",
        responses={200: OrganizationSerializer, 403: ErrorResponseSerializer, **ERRORS},
    ),
)
@extend_schema(tags=["Organizations"])
class OrganizationViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = OrganizationSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # schema generation has no user
            return Organization.objects.none()
        # Only organizations where the user has an active membership. Another
        # organization's ID therefore gives 404.
        my_role = Membership.objects.filter(
            organization=OuterRef("pk"), user=self.request.user, is_active=True
        ).values("role")[:1]
        return (
            Organization.objects.filter(
                is_active=True,
                memberships__user=self.request.user,
                memberships__is_active=True,
            )
            .annotate(my_role=Subquery(my_role))
            .order_by("name")
        )

    def perform_create(self, serializer):
        organization = create_organization(
            user=self.request.user, name=serializer.validated_data["name"]
        )
        organization.my_role = Role.OWNER
        serializer.instance = organization

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def perform_update(self, serializer):
        organization = serializer.instance
        if organization.my_role not in (Role.OWNER, Role.ADMIN):
            raise PermissionDenied()
        name = serializer.validated_data.get("name", organization.name)
        update_organization(organization=organization, name=name)
