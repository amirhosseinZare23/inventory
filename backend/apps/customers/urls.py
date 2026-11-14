from rest_framework.routers import DefaultRouter

from apps.customers import views

router = DefaultRouter()
router.include_root_view = False
router.register("customers", views.CustomerViewSet, basename="customer")

urlpatterns = router.urls
