from decimal import Decimal

from django.db.models import DecimalField, ExpressionWrapper, F, Prefetch, Sum, Value
from django.db.models.functions import Coalesce

from apps.purchases.models import PurchaseOrder, PurchaseOrderItem, PurchaseReceipt

MONEY = DecimalField(max_digits=20, decimal_places=5)


def purchase_order_list(organization=None):
    """Orders with supplier, warehouse and lines loaded in a fixed number of queries,
    and `total_amount` (sum of quantity x unit price) computed by the database."""
    line_total = ExpressionWrapper(
        F("items__quantity") * F("items__unit_price"), output_field=MONEY
    )
    queryset = (
        PurchaseOrder.objects.select_related("supplier", "warehouse", "created_by", "approved_by")
        .prefetch_related(
            Prefetch(
                "items",
                queryset=PurchaseOrderItem.objects.select_related("product", "product__unit"),
            ),
            Prefetch("receipts", queryset=PurchaseReceipt.objects.select_related("received_by")),
        )
        .annotate(total_amount=Coalesce(Sum(line_total), Value(Decimal("0")), output_field=MONEY))
        .order_by("-created_at", "-id")
    )
    if organization is not None:
        queryset = queryset.filter(organization=organization)
    return queryset
