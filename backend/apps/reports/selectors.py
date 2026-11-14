"""Report queries. Each one runs a small, fixed number of SQL queries: the database groups
and sums the rows; Python only formats the result."""

from decimal import Decimal

from django.db.models import DecimalField, ExpressionWrapper, F, Q, Sum, Value
from django.db.models.functions import Coalesce

from apps.inventory.models import InventoryBalance, StockMovement

QTY = DecimalField(max_digits=20, decimal_places=3)
MONEY = DecimalField(max_digits=24, decimal_places=5)
ZERO = Value(Decimal("0"))


def _q2(value) -> str:
    return str(Decimal(value).quantize(Decimal("0.01")))


def inventory_valuation(*, organization, warehouse=None) -> dict:
    """Stock value = quantity x the product's current purchase price.

    This simple method ignores what was actually paid for each unit; FIFO or
    weighted-average costing is out of scope.
    """
    balances = InventoryBalance.objects.filter(organization=organization, quantity__gt=0)
    if warehouse is not None:
        balances = balances.filter(warehouse=warehouse)
    value = ExpressionWrapper(F("quantity") * F("product__purchase_price"), output_field=MONEY)

    products = (
        balances.values("product_id", "product__sku", "product__name", "product__purchase_price")
        # Not named "quantity": that would hide the model field used inside `value`.
        .annotate(total_quantity=Sum("quantity", output_field=QTY), value=Sum(value))
        .order_by("product__name")
    )
    per_warehouse = (
        balances.values("warehouse_id", "warehouse__code", "warehouse__name")
        .annotate(value=Sum(value))
        .order_by("warehouse__name")
    )
    total = balances.aggregate(total=Coalesce(Sum(value), ZERO, output_field=MONEY))["total"]

    return {
        "items": [
            {
                "product": row["product_id"],
                "sku": row["product__sku"],
                "name": row["product__name"],
                "quantity": str(row["total_quantity"]),
                "unit_cost": str(row["product__purchase_price"]),
                "value": _q2(row["value"]),
            }
            for row in products
        ],
        "warehouses": [
            {
                "warehouse": row["warehouse_id"],
                "code": row["warehouse__code"],
                "name": row["warehouse__name"],
                "value": _q2(row["value"]),
            }
            for row in per_warehouse
        ],
        "total_value": _q2(total),
    }


def stock_movement_report(*, organization, date_from=None, date_to=None, warehouse=None) -> dict:
    """Total quantity in, out and net per product in a date range (both ends inclusive).

    `Sum(..., filter=Q(...))` is conditional aggregation: one pass over the rows computes
    the incoming and outgoing totals separately.
    """
    movements = StockMovement.objects.filter(organization=organization)
    if date_from:
        movements = movements.filter(created_at__date__gte=date_from)
    if date_to:
        movements = movements.filter(created_at__date__lte=date_to)
    if warehouse is not None:
        movements = movements.filter(warehouse=warehouse)

    rows = (
        movements.values("product_id", "product__sku", "product__name")
        .annotate(
            total_in=Coalesce(Sum("quantity", filter=Q(quantity__gt=0)), ZERO, output_field=QTY),
            total_out=Coalesce(Sum("quantity", filter=Q(quantity__lt=0)), ZERO, output_field=QTY),
            net=Coalesce(Sum("quantity"), ZERO, output_field=QTY),
        )
        .order_by("product__name")
    )
    return {
        "date_from": date_from.isoformat() if date_from else None,
        "date_to": date_to.isoformat() if date_to else None,
        "items": [
            {
                "product": row["product_id"],
                "sku": row["product__sku"],
                "name": row["product__name"],
                "total_in": str(row["total_in"]),
                "total_out": str(-row["total_out"]),
                "net": str(row["net"]),
            }
            for row in rows
        ],
    }
