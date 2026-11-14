from django.urls import path
from rest_framework.routers import DefaultRouter

from apps.inventory import views

router = DefaultRouter()
router.include_root_view = False
# Registered before "inventory" so "movements" is not read as a balance ID.
router.register("inventory/movements", views.StockMovementViewSet, basename="stock-movement")
router.register("inventory", views.InventoryBalanceViewSet, basename="inventory-balance")

urlpatterns = [
    path("inventory/adjustments/", views.AdjustmentView.as_view(), name="inventory-adjustments"),
    path("inventory/summary/", views.InventorySummaryView.as_view(), name="inventory-summary"),
    path("inventory/low-stock/", views.LowStockView.as_view(), name="inventory-low-stock"),
    *router.urls,
]
