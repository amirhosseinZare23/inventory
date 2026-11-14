from django.db.models import Prefetch

from apps.transfers.models import StockTransfer, StockTransferItem


def transfer_list(organization=None):
    queryset = (
        StockTransfer.objects.select_related(
            "source", "destination", "created_by", "shipped_by", "received_by"
        )
        .prefetch_related(
            Prefetch(
                "items",
                queryset=StockTransferItem.objects.select_related("product", "product__unit"),
            )
        )
        .order_by("-created_at", "-id")
    )
    if organization is not None:
        queryset = queryset.filter(organization=organization)
    return queryset
