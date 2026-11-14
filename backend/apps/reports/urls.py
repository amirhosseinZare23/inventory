from django.urls import path

from apps.reports import views

urlpatterns = [
    path("reports/dashboard/", views.DashboardView.as_view(), name="report-dashboard"),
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
    path("reports/purchases/", views.PurchaseReportView.as_view(), name="report-purchases"),
    path("reports/sales/", views.SalesReportView.as_view(), name="report-sales"),
    path("reports/exports/", views.ReportExportCreateView.as_view(), name="report-export-create"),
    path(
        "reports/exports/<int:pk>/",
        views.ReportExportDetailView.as_view(),
        name="report-export-detail",
    ),
]
