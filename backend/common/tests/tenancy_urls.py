"""A test-only endpoint over Membership (a model with an `organization` field) used to
test tenant resolution and role permissions without depending on a business app."""

from django.urls import include, path
from rest_framework import serializers
from rest_framework.routers import DefaultRouter

from apps.organizations.models import Membership
from common.permissions import ANY_MEMBER, MANAGER_UP, OWNER
from common.tenancy import OrganizationScopedViewSet


class _MembershipSerializer(serializers.ModelSerializer):
    class Meta:
        model = Membership
        fields = ["id", "role"]


class MembershipProbeViewSet(OrganizationScopedViewSet):
    queryset = Membership.objects.all()
    serializer_class = _MembershipSerializer
    role_map = {
        "default": ANY_MEMBER,
        "create": MANAGER_UP,
        "partial_update": MANAGER_UP,
        "destroy": OWNER,
    }


class NoRoleMapViewSet(OrganizationScopedViewSet):
    queryset = Membership.objects.all()
    serializer_class = _MembershipSerializer


router = DefaultRouter()
router.register("probe", MembershipProbeViewSet, basename="probe")
router.register("no-role-map", NoRoleMapViewSet, basename="no-role-map")

urlpatterns = [path("", include(router.urls))]
