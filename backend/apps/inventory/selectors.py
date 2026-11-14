"""Read queries for inventory. All of them join the related rows the API shows, so a page of
results costs a fixed number of queries."""

from apps.inventory.models import InventoryBalance, StockMovement


def balance_list(organization=None):
    queryset = InventoryBalance.objects.select_related(
        "product", "product__unit", "warehouse"
    ).order_by("product__name", "warehouse__name")
    if organization is not None:
        queryset = queryset.filter(organization=organization)
    return queryset


def movement_list(organization=None):
    queryset = StockMovement.objects.select_related(
        "product", "product__unit", "warehouse", "created_by"
    ).order_by("-created_at", "-id")
    if organization is not None:
        queryset = queryset.filter(organization=organization)
    return queryset
