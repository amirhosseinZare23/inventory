import django_filters

from apps.inventory.models import InventoryBalance, MovementType, StockMovement


class BalanceFilter(django_filters.FilterSet):
    category = django_filters.NumberFilter(field_name="product__category", label="Category ID")
    in_stock = django_filters.BooleanFilter(
        method="filter_in_stock", label="true: quantity > 0, false: quantity = 0"
    )

    class Meta:
        model = InventoryBalance
        fields = ["warehouse", "product"]

    def filter_in_stock(self, queryset, name, value):
        return queryset.filter(quantity__gt=0) if value else queryset.filter(quantity=0)


class MovementFilter(django_filters.FilterSet):
    movement_type = django_filters.ChoiceFilter(choices=MovementType.choices)
    created_after = django_filters.DateFilter(
        field_name="created_at", lookup_expr="date__gte", label="From date (inclusive)"
    )
    created_before = django_filters.DateFilter(
        field_name="created_at", lookup_expr="date__lte", label="To date (inclusive)"
    )

    class Meta:
        model = StockMovement
        fields = ["product", "warehouse", "movement_type", "reference_type", "reference_id"]
