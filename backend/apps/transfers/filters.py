import django_filters

from apps.transfers.models import StockTransfer, TransferStatus


class TransferFilter(django_filters.FilterSet):
    status = django_filters.ChoiceFilter(choices=TransferStatus.choices)

    class Meta:
        model = StockTransfer
        fields = ["status", "source", "destination"]
