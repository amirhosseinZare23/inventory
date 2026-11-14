"""Product writes, recorded in the audit log."""

from django.db import transaction

from apps.audit import actions as audit_actions
from apps.audit.services import diff, record, snapshot
from apps.products.models import Product

AUDITED_FIELDS = [
    "name",
    "sku",
    "barcode",
    "description",
    "category",
    "unit",
    "purchase_price",
    "selling_price",
    "minimum_stock",
    "is_active",
]


@transaction.atomic
def create_product(*, organization, user, **data) -> Product:
    product = Product.objects.create(organization=organization, **data)
    record(
        organization=organization,
        actor=user,
        action=audit_actions.PRODUCT_CREATED,
        resource=product,
        changes={"after": snapshot(product, AUDITED_FIELDS)},
    )
    return product


@transaction.atomic
def update_product(*, product: Product, user, **data) -> Product:
    before = snapshot(product, AUDITED_FIELDS)
    for name, value in data.items():
        setattr(product, name, value)
    product.save()
    changes = diff(before, snapshot(product, AUDITED_FIELDS))
    if changes["after"]:
        record(
            organization=product.organization,
            actor=user,
            action=audit_actions.PRODUCT_UPDATED,
            resource=product,
            changes=changes,
        )
    return product


@transaction.atomic
def deactivate_product(*, product: Product, user) -> Product:
    if product.is_active:
        product.is_active = False
        product.save(update_fields=["is_active", "updated_at"])
        record(
            organization=product.organization,
            actor=user,
            action=audit_actions.PRODUCT_DEACTIVATED,
            resource=product,
            changes={"before": {"is_active": True}, "after": {"is_active": False}},
        )
    return product
