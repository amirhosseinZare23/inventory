from rest_framework.routers import DefaultRouter

from apps.suppliers import views

router = DefaultRouter()
router.include_root_view = False
router.register("suppliers", views.SupplierViewSet, basename="supplier")

urlpatterns = router.urls
