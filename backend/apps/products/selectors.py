"""Read queries for products.

`select_related` joins the category and unit tables into the same SQL query. Without it,
serializing a page of 20 products would run 1 query for the list plus 2 per product for
`category_detail` and `unit_detail` (the "N+1 queries" problem).
"""

from apps.products.models import Product


def product_list(organization=None):
    queryset = Product.objects.select_related("category", "unit")
    if organization is not None:
        queryset = queryset.filter(organization=organization)
    return queryset
