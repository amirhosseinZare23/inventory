from rest_framework.routers import DefaultRouter

from apps.organizations import views

router = DefaultRouter()
router.include_root_view = False
router.register("organizations", views.OrganizationViewSet, basename="organization")

urlpatterns = router.urls
