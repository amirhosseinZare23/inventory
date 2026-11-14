import django_filters

from apps.products.models import Product


class ProductFilter(django_filters.FilterSet):
    min_price = django_filters.NumberFilter(
        field_name="selling_price", lookup_expr="gte", label="Minimum selling price"
    )
    max_price = django_filters.NumberFilter(
        field_name="selling_price", lookup_expr="lte", label="Maximum selling price"
    )

    class Meta:
        model = Product
        fields = ["category", "unit", "is_active"]
