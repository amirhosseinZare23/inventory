from rest_framework.routers import DefaultRouter

from apps.sales import views

router = DefaultRouter()
router.include_root_view = False
router.register("sales", views.SalesOrderViewSet, basename="sales-order")

urlpatterns = router.urls
