from decimal import Decimal

from django.db.models import DecimalField, ExpressionWrapper, F, Prefetch, Sum, Value
from django.db.models.functions import Coalesce

from apps.sales.models import SalesOrder, SalesOrderItem

MONEY = DecimalField(max_digits=20, decimal_places=5)


def sales_order_list(organization=None):
    line_total = ExpressionWrapper(
        F("items__quantity") * F("items__unit_price"), output_field=MONEY
    )
    queryset = (
        SalesOrder.objects.select_related(
            "customer", "warehouse", "created_by", "confirmed_by", "dispatched_by"
        )
        .prefetch_related(
            Prefetch(
                "items", queryset=SalesOrderItem.objects.select_related("product", "product__unit")
            )
        )
        .annotate(total_amount=Coalesce(Sum(line_total), Value(Decimal("0")), output_field=MONEY))
        .order_by("-created_at", "-id")
    )
    if organization is not None:
        queryset = queryset.filter(organization=organization)
    return queryset
