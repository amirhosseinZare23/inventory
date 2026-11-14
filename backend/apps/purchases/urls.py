from rest_framework.routers import DefaultRouter

from apps.purchases import views

router = DefaultRouter()
router.include_root_view = False
router.register("purchases", views.PurchaseOrderViewSet, basename="purchase-order")

urlpatterns = router.urls
