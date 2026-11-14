"""Purchase order workflow.

    DRAFT -> SUBMITTED -> APPROVED -> PARTIALLY_RECEIVED -> RECEIVED
    SUBMITTED -> REJECTED
    DRAFT | SUBMITTED | APPROVED -> CANCELLED

Stock changes only when goods are received (see `receive_order`), never when an order is
created, edited, submitted or approved.
"""

from django.db import transaction
from django.utils import timezone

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


# Which statuses each action may start from, and the status it moves to.
TRANSITIONS = {
    "submit": ({PurchaseStatus.DRAFT}, PurchaseStatus.SUBMITTED),
    "approve": ({PurchaseStatus.SUBMITTED}, PurchaseStatus.APPROVED),
    "reject": ({PurchaseStatus.SUBMITTED}, PurchaseStatus.REJECTED),
    # Once anything was received the order cannot be cancelled: PARTIALLY_RECEIVED is not here.
    "cancel": (
        {PurchaseStatus.DRAFT, PurchaseStatus.SUBMITTED, PurchaseStatus.APPROVED},
        PurchaseStatus.CANCELLED,
    ),
}


@transaction.atomic
def _transition(order: PurchaseOrder, action: str, **extra_fields) -> PurchaseOrder:
    allowed, target = TRANSITIONS[action]
    order = _lock(order)  # checked on the locked row: two parallel approvals cannot both pass
    _ensure_status(order, allowed)
    order.status = target
    for name, value in extra_fields.items():
        setattr(order, name, value)
    order.save()
    return order


def submit_order(*, order: PurchaseOrder, user) -> PurchaseOrder:
    return _transition(order, "submit")


def approve_order(*, order: PurchaseOrder, user) -> PurchaseOrder:
    return _transition(order, "approve", approved_by=user, approved_at=timezone.now())


def reject_order(*, order: PurchaseOrder, user) -> PurchaseOrder:
    return _transition(order, "reject")


def cancel_order(*, order: PurchaseOrder, user) -> PurchaseOrder:
    return _transition(order, "cancel")
