import django_filters

from apps.sales.models import SalesOrder, SalesStatus


class SalesOrderFilter(django_filters.FilterSet):
    status = django_filters.ChoiceFilter(choices=SalesStatus.choices)
    created_after = django_filters.DateFilter(field_name="created_at", lookup_expr="date__gte")
    created_before = django_filters.DateFilter(field_name="created_at", lookup_expr="date__lte")

    class Meta:
        model = SalesOrder
        fields = ["status", "customer", "warehouse"]
