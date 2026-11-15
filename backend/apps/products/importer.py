"""Product import from CSV.

Columns: name, sku, barcode, category, unit, purchase_price, selling_price, minimum_stock.
`category` and `unit` are names that must already exist in the organization.
Every row is validated with the same serializer as the API. Invalid rows are reported with
their row number and error codes and do not stop the import.
"""

import csv
import io

from apps.products.models import Category, Product, Unit
from apps.products.serializers import ProductSerializer

COLUMNS = [
    "name",
    "sku",
    "barcode",
    "category",
    "unit",
    "purchase_price",
    "selling_price",
    "minimum_stock",
]
BATCH_SIZE = 500


def _codes(detail):
    """Flatten DRF error details to {field: [codes]}."""
    if isinstance(detail, dict):
        return {
            field: [getattr(e, "code", "invalid") for e in errors]
            for field, errors in detail.items()
        }
    return {"non_field_errors": [getattr(e, "code", "invalid") for e in detail]}


def import_products(*, organization, content: bytes) -> tuple[int, int, list[dict]]:
    """Returns (total rows, created products, row errors)."""
    text = content.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    missing = {"name", "sku", "unit"} - set(reader.fieldnames or [])
    if missing:
        return 0, 0, [{"row": 1, "errors": {"header": [f"missing_{c}" for c in sorted(missing)]}}]

    categories = {c.name.lower(): c.pk for c in Category.objects.filter(organization=organization)}
    units = {u.name.lower(): u.pk for u in Unit.objects.filter(organization=organization)}
    existing_skus = set(
        Product.objects.filter(organization=organization).values_list("sku", flat=True)
    )

    to_create, errors, seen = [], [], set()
    total = 0
    for row_number, row in enumerate(reader, start=2):  # row 1 is the header
        total += 1
        data = {key: (row.get(key) or "").strip() for key in COLUMNS}
        payload = {
            "name": data["name"],
            "sku": data["sku"],
            "barcode": data["barcode"],
            "category": categories.get(data["category"].lower()) if data["category"] else None,
            "unit": units.get(data["unit"].lower()),
        }
        for price in ("purchase_price", "selling_price", "minimum_stock"):
            if data[price]:
                payload[price] = data[price]
        row_errors = {}
        if data["category"] and payload["category"] is None:
            row_errors["category"] = ["does_not_exist"]
        sku = data["sku"].upper()
        if sku in seen:
            row_errors["sku"] = ["duplicate_in_file"]
        serializer = ProductSerializer(data=payload, context={"organization": organization})
        if not serializer.is_valid():
            row_errors.update(_codes(serializer.errors))
        if sku in existing_skus and "sku" not in row_errors:
            row_errors["sku"] = ["unique"]
        if row_errors:
            errors.append({"row": row_number, "errors": row_errors})
            continue
        seen.add(sku)
        to_create.append(Product(organization=organization, **serializer.validated_data))

    Product.objects.bulk_create(to_create, batch_size=BATCH_SIZE)
    return total, len(to_create), errors
