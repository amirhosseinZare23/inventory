"""Routes of API version 1. Each app adds its own `urls.py` here."""

from django.urls import include, path

urlpatterns = [
    path("", include("apps.accounts.urls")),
    path("", include("apps.organizations.urls")),
    path("", include("apps.warehouses.urls")),
    path("", include("apps.products.urls")),
    path("", include("apps.suppliers.urls")),
    path("", include("apps.customers.urls")),
    path("", include("apps.inventory.urls")),
    path("", include("apps.purchases.urls")),
    path("", include("apps.sales.urls")),
    path("", include("apps.transfers.urls")),
    path("", include("apps.audit.urls")),
    path("", include("apps.reports.urls")),
    path("", include("apps.notifications.urls")),
]
