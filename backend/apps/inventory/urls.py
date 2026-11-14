from django.urls import path

from apps.inventory import views

urlpatterns = [
    path("inventory/adjustments/", views.AdjustmentView.as_view(), name="inventory-adjustments"),
]
