"""Read queries for inventory. All of them join the related rows the API shows, so a page of
results costs a fixed number of queries."""

from decimal import Decimal

from django.db.models import DecimalField, F, Sum, Value
from django.db.models.functions import Coalesce

from apps.inventory.models import InventoryBalance, StockMovement
from apps.products.models import Product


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


def inventory_summary(organization=None):
    """Products with their total quantity across all warehouses.

    The database does the sum with GROUP BY; Python never loops over balances.
    `Coalesce(..., 0)` turns "no balance rows" (SUM = NULL) into 0.
    """
    queryset = Product.objects.select_related("unit").annotate(
        total_quantity=Coalesce(
            Sum("balances__quantity"),
            Value(Decimal("0")),
            output_field=DecimalField(max_digits=14, decimal_places=3),
        )
    )
    if organization is not None:
        queryset = queryset.filter(organization=organization)
    return queryset.order_by("name")


def low_stock_products(organization=None):
    """Active products whose total quantity is below their minimum stock.
    A minimum of 0 means "no minimum", so those products are never low."""
    return inventory_summary(organization).filter(
        is_active=True, minimum_stock__gt=0, total_quantity__lt=F("minimum_stock")
    )


def available_quantities(*, organization, warehouse, product_ids) -> dict[int, Decimal]:
    """Current quantity of each product in one warehouse; products without a balance get 0."""
    found = dict(
        InventoryBalance.objects.filter(
            organization=organization, warehouse=warehouse, product_id__in=product_ids
        ).values_list("product_id", "quantity")
    )
    return {product_id: found.get(product_id, Decimal("0")) for product_id in product_ids}
