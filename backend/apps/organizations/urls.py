from django.urls import path
from rest_framework.routers import DefaultRouter

from apps.organizations import views

router = DefaultRouter()
router.include_root_view = False
router.register("organizations", views.OrganizationViewSet, basename="organization")

members = views.MemberViewSet.as_view({"get": "list", "post": "create"})
member_detail = views.MemberViewSet.as_view({"patch": "partial_update", "delete": "destroy"})

urlpatterns = [
    *router.urls,
    path("organizations/<int:organization_pk>/members/", members, name="organization-members"),
    path(
        "organizations/<int:organization_pk>/members/<int:pk>/",
        member_detail,
        name="organization-member-detail",
    ),
]
