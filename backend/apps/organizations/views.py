from django.db.models import OuterRef, Subquery
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import mixins, status, viewsets
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.response import Response

from apps.organizations.models import Membership, Organization, Role
from apps.organizations.serializers import (
    MemberCreateSerializer,
    MemberSerializer,
    MemberUpdateSerializer,
    OrganizationSerializer,
)
from apps.organizations.services import (
    add_member,
    change_member,
    create_organization,
    remove_member,
    update_organization,
)
from common.permissions import ADMIN_UP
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


MEMBER_ERRORS = {
    400: ErrorResponseSerializer,
    401: ErrorResponseSerializer,
    403: ErrorResponseSerializer,
    404: ErrorResponseSerializer,
}


@extend_schema_view(
    list=extend_schema(summary="List members", responses={200: MemberSerializer, **MEMBER_ERRORS}),
    create=extend_schema(
        summary="Add a member",
        description="Adds an existing user by email. Only an OWNER can grant the OWNER role. "
        "Errors on `email`: `user_not_found`, `already_member`.",
        request=MemberCreateSerializer,
        responses={201: MemberSerializer, **MEMBER_ERRORS},
    ),
    partial_update=extend_schema(
        summary="Change a member's role or status",
        description="Only an OWNER can change another OWNER or grant OWNER. The last active "
        "OWNER cannot be demoted or deactivated (409 `last_owner`). Nobody can change their "
        "own membership.",
        request=MemberUpdateSerializer,
        responses={200: MemberSerializer, 409: ErrorResponseSerializer, **MEMBER_ERRORS},
    ),
    destroy=extend_schema(
        summary="Remove a member",
        description="A member can also remove themselves to leave the organization. The last "
        "active OWNER cannot be removed (409 `last_owner`).",
        responses={204: None, 409: ErrorResponseSerializer, **MEMBER_ERRORS},
    ),
)
@extend_schema(tags=["Organization members"])
class MemberViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """Members of the organization given in the URL. Roles: OWNER, ADMIN.
    Any member may remove themselves."""

    serializer_class = MemberSerializer
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.actor = (
            Membership.objects.select_related("organization")
            .filter(
                user=request.user,
                organization_id=kwargs["organization_pk"],
                is_active=True,
                organization__is_active=True,
            )
            .first()
        )
        if self.actor is None:
            raise NotFound()
        leaving = self.action == "destroy" and str(kwargs.get("pk")) == str(self.actor.pk)
        if self.actor.role not in ADMIN_UP and not leaving:
            raise PermissionDenied()

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Membership.objects.none()
        return (
            Membership.objects.filter(organization_id=self.kwargs["organization_pk"])
            .select_related("user")
            .order_by("user__email")
        )

    def create(self, request, *args, **kwargs):
        serializer = MemberCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        membership = add_member(
            organization=self.actor.organization, actor=self.actor, **serializer.validated_data
        )
        return Response(MemberSerializer(membership).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        # partial=True: fields that were not sent are skipped. Without it, an HTML form
        # body without `is_active` would be read as is_active=False.
        serializer = MemberUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        membership = change_member(
            membership=self.get_object(), actor=self.actor, **serializer.validated_data
        )
        return Response(MemberSerializer(membership).data)

    def destroy(self, request, *args, **kwargs):
        remove_member(membership=self.get_object(), actor=self.actor)
        return Response(status=status.HTTP_204_NO_CONTENT)
