from django.urls import path

from apps.reports import views

urlpatterns = [
    path(
        "reports/inventory-valuation/",
        views.InventoryValuationView.as_view(),
        name="report-inventory-valuation",
    ),
    path(
        "reports/stock-movements/",
        views.StockMovementReportView.as_view(),
        name="report-stock-movements",
    ),
]
