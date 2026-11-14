from rest_framework.routers import DefaultRouter

from apps.transfers import views

router = DefaultRouter()
router.include_root_view = False
router.register("transfers", views.StockTransferViewSet, basename="stock-transfer")

urlpatterns = router.urls
