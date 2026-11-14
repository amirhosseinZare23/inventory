"""Report queries. Each one runs a small, fixed number of SQL queries: the database groups
and sums the rows; Python only formats the result."""

from decimal import Decimal

from django.db.models import (
    Count,
    DecimalField,
    ExpressionWrapper,
    F,
    OuterRef,
    Q,
    Subquery,
    Sum,
    Value,
)
from django.db.models.functions import Coalesce

from apps.inventory.models import InventoryBalance, StockMovement
from apps.purchases.models import PurchaseOrder, PurchaseOrderItem, PurchaseReceipt
from apps.sales.models import SalesOrder, SalesOrderItem
from apps.suppliers.models import Supplier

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


TOP_LIMIT = 10


def _top_products(queryset, quantity_field: str) -> list[dict]:
    rows = (
        queryset.values("product_id", "product__sku", "product__name")
        .annotate(total=Sum(quantity_field, output_field=QTY))
        .order_by("-total", "product__name")[:TOP_LIMIT]
    )
    return [
        {
            "product": row["product_id"],
            "sku": row["product__sku"],
            "name": row["product__name"],
            "quantity": str(abs(row["total"])),
        }
        for row in rows
    ]


def purchase_report(*, organization, date_from=None, date_to=None, warehouse=None) -> dict:
    """What was actually received in the date range: per supplier and the top products.

    Receipt lines exist only as PURCHASE_RECEIPT movements, so each movement is linked to its
    order (through the receipt) and to the order line's unit price with subqueries.
    Drafts, approvals and cancelled orders do not count; only received quantities do.
    """
    movements = StockMovement.objects.filter(
        organization=organization, movement_type="PURCHASE_RECEIPT"
    )
    if date_from:
        movements = movements.filter(created_at__date__gte=date_from)
    if date_to:
        movements = movements.filter(created_at__date__lte=date_to)
    if warehouse is not None:
        movements = movements.filter(warehouse=warehouse)

    order_id = PurchaseReceipt.objects.filter(pk=OuterRef("reference_id")).values("order_id")[:1]
    with_order = movements.annotate(order_ref=Subquery(order_id))
    unit_price = PurchaseOrderItem.objects.filter(
        order_id=OuterRef("order_ref"), product_id=OuterRef("product_id")
    ).values("unit_price")[:1]
    supplier = PurchaseOrder.objects.filter(pk=OuterRef("order_ref")).values("supplier_id")[:1]
    line_value = ExpressionWrapper(F("quantity") * F("unit_price_ref"), output_field=MONEY)

    per_supplier = (
        with_order.annotate(unit_price_ref=Subquery(unit_price), supplier_ref=Subquery(supplier))
        .values("supplier_ref")
        .annotate(orders=Count("order_ref", distinct=True), value=Sum(line_value))
        .order_by("-value")
    )
    rows = list(per_supplier)
    names = dict(
        Supplier.objects.filter(pk__in=[r["supplier_ref"] for r in rows]).values_list("pk", "name")
    )
    return {
        "date_from": date_from.isoformat() if date_from else None,
        "date_to": date_to.isoformat() if date_to else None,
        "suppliers": [
            {
                "supplier": row["supplier_ref"],
                "name": names.get(row["supplier_ref"], ""),
                "orders": row["orders"],
                "value": _q2(row["value"] or 0),
            }
            for row in rows
        ],
        "top_products": _top_products(movements, "quantity"),
    }


def sales_report(*, organization, date_from=None, date_to=None, warehouse=None) -> dict:
    """Dispatched orders in the date range (by dispatch time): per customer and top products."""
    orders = SalesOrder.objects.filter(organization=organization, status="DISPATCHED")
    if date_from:
        orders = orders.filter(dispatched_at__date__gte=date_from)
    if date_to:
        orders = orders.filter(dispatched_at__date__lte=date_to)
    if warehouse is not None:
        orders = orders.filter(warehouse=warehouse)

    items = SalesOrderItem.objects.filter(order__in=orders)
    line_value = ExpressionWrapper(F("quantity") * F("unit_price"), output_field=MONEY)
    per_customer = (
        items.values("order__customer_id", "order__customer__name")
        .annotate(orders=Count("order_id", distinct=True), value=Sum(line_value))
        .order_by("-value")
    )
    return {
        "date_from": date_from.isoformat() if date_from else None,
        "date_to": date_to.isoformat() if date_to else None,
        "customers": [
            {
                "customer": row["order__customer_id"],
                "name": row["order__customer__name"],
                "orders": row["orders"],
                "value": _q2(row["value"] or 0),
            }
            for row in per_customer
        ],
        "top_products": _top_products(items, "quantity"),
    }


def dashboard_summary(*, organization) -> dict:
    """Key numbers for the dashboard. Slightly old values are acceptable here, so the view
    caches the result for a short time."""
    from apps.inventory.selectors import low_stock_products

    purchases = PurchaseOrder.objects.filter(organization=organization)
    return {
        "inventory_value": inventory_valuation(organization=organization)["total_value"],
        "low_stock_count": low_stock_products(organization).count(),
        "purchases_awaiting_approval": purchases.filter(status="SUBMITTED").count(),
        "purchases_awaiting_receipt": purchases.filter(
            status__in=["APPROVED", "PARTIALLY_RECEIVED"]
        ).count(),
        "sales_awaiting_dispatch": SalesOrder.objects.filter(
            organization=organization, status="CONFIRMED"
        ).count(),
    }
