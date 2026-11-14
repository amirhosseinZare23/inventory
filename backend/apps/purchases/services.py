"""Purchase order workflow.

    DRAFT -> SUBMITTED -> APPROVED -> PARTIALLY_RECEIVED -> RECEIVED
    SUBMITTED -> REJECTED
    DRAFT | SUBMITTED | APPROVED -> CANCELLED

Stock changes only when goods are received (see `receive_order`), never when an order is
created, edited, submitted or approved.
"""

from django.db import transaction

from apps.organizations.services import next_number
from apps.purchases.models import PurchaseOrder, PurchaseOrderItem, PurchaseStatus
from common.exceptions import InvalidStateError


def _ensure_status(order: PurchaseOrder, allowed: set[str]) -> None:
    if order.status not in allowed:
        raise InvalidStateError(
            f"This action is not allowed while the order is {order.status}.",
            details={"current": order.status, "allowed": sorted(allowed)},
        )


def _lock(order: PurchaseOrder) -> PurchaseOrder:
    """Reload the order with a row lock, so its status cannot change under us."""
    return PurchaseOrder.objects.select_for_update().get(pk=order.pk)


def _create_items(order: PurchaseOrder, items: list[dict]) -> None:
    PurchaseOrderItem.objects.bulk_create(
        [
            PurchaseOrderItem(
                order=order,
                product=item["product"],
                quantity=item["quantity"],
                unit_price=item["unit_price"],
            )
            for item in items
        ]
    )


@transaction.atomic
def create_purchase_order(
    *, organization, user, supplier, warehouse, items: list[dict], note: str = ""
) -> PurchaseOrder:
    order = PurchaseOrder.objects.create(
        organization=organization,
        number=next_number(organization=organization, key="PO"),
        supplier=supplier,
        warehouse=warehouse,
        note=note,
        created_by=user,
    )
    _create_items(order, items)
    return order


@transaction.atomic
def update_purchase_order(*, order: PurchaseOrder, items: list[dict] | None = None, **fields):
    """Change a DRAFT order. When `items` is given, it replaces all lines."""
    order = _lock(order)
    _ensure_status(order, {PurchaseStatus.DRAFT})
    for name, value in fields.items():
        setattr(order, name, value)
    order.save()
    if items is not None:
        order.items.all().delete()
        _create_items(order, items)
    return order
