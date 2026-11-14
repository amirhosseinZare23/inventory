from rest_framework.routers import DefaultRouter

from apps.warehouses import views

router = DefaultRouter()
router.include_root_view = False
router.register("warehouses", views.WarehouseViewSet, basename="warehouse")

urlpatterns = router.urls
