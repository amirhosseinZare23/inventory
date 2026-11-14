"""Purchase order workflow.

    DRAFT -> SUBMITTED -> APPROVED -> PARTIALLY_RECEIVED -> RECEIVED
    SUBMITTED -> REJECTED
    DRAFT | SUBMITTED | APPROVED -> CANCELLED

Stock changes only when goods are received (see `receive_order`), never when an order is
created, edited, submitted or approved.
"""

from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.audit import actions as audit_actions
from apps.audit.services import record
from apps.inventory.models import MovementType
from apps.inventory.services import StockChange, apply_stock_changes
from apps.organizations.services import next_number
from apps.purchases.models import PurchaseOrder, PurchaseOrderItem, PurchaseReceipt, PurchaseStatus
from common.exceptions import InvalidOperationError, InvalidStateError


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


AUDIT_ACTIONS = {
    "submit": audit_actions.PURCHASE_SUBMITTED,
    "approve": audit_actions.PURCHASE_APPROVED,
    "reject": audit_actions.PURCHASE_REJECTED,
    "cancel": audit_actions.PURCHASE_CANCELLED,
}


@transaction.atomic
def _transition(order: PurchaseOrder, action: str, user, **extra_fields) -> PurchaseOrder:
    allowed, target = TRANSITIONS[action]
    order = _lock(order)  # checked on the locked row: two parallel approvals cannot both pass
    _ensure_status(order, allowed)
    before = order.status
    order.status = target
    for name, value in extra_fields.items():
        setattr(order, name, value)
    order.save()
    record(
        organization=order.organization,
        actor=user,
        action=AUDIT_ACTIONS[action],
        resource=order,
        changes={"before": {"status": before}, "after": {"status": target}},
        metadata={"number": order.number},
    )
    return order


def submit_order(*, order: PurchaseOrder, user) -> PurchaseOrder:
    return _transition(order, "submit", user)


def approve_order(*, order: PurchaseOrder, user) -> PurchaseOrder:
    return _transition(order, "approve", user, approved_by=user, approved_at=timezone.now())


def reject_order(*, order: PurchaseOrder, user) -> PurchaseOrder:
    return _transition(order, "reject", user)


def cancel_order(*, order: PurchaseOrder, user) -> PurchaseOrder:
    return _transition(order, "cancel", user)


# --- Receiving -----------------------------------------------------------------------


@transaction.atomic
def receive_order(
    *,
    order: PurchaseOrder,
    user,
    items: list[dict] | None = None,
    note: str = "",
    idempotency_key: str | None = None,
) -> PurchaseOrder:
    """Receive goods into the order's warehouse and increase stock.

    `items` is a list of {"product": Product, "quantity": Decimal}. Without items, everything
    that is still outstanding is received. Everything happens in one transaction: if any
    line fails, no stock changes and no receipt is stored.
    """
    order = _lock(order)
    # Checked after the lock: a parallel request with the same key waits for the first one
    # to commit and then finds its receipt here.
    if (
        idempotency_key
        and PurchaseReceipt.objects.filter(
            organization_id=order.organization_id, idempotency_key=idempotency_key
        ).exists()
    ):
        return order
    _ensure_status(order, {PurchaseStatus.APPROVED, PurchaseStatus.PARTIALLY_RECEIVED})

    lines = {line.product_id: line for line in order.items.select_related("product")}
    if items is None:
        requested = {pid: line.outstanding_quantity for pid, line in lines.items()}
    else:
        requested = {}
        for item in items:
            product_id = item["product"].pk
            if product_id not in lines:
                raise InvalidOperationError(
                    "The product is not on this order.",
                    code="product_not_on_order",
                    details={"product": product_id},
                )
            requested[product_id] = requested.get(product_id, Decimal("0")) + item["quantity"]
    requested = {pid: qty for pid, qty in requested.items() if qty > 0}
    if not requested:
        raise InvalidOperationError("Nothing to receive.", code="nothing_to_receive")

    for product_id, quantity in requested.items():
        outstanding = lines[product_id].outstanding_quantity
        if quantity > outstanding:
            raise InvalidOperationError(
                "The quantity is more than what is still outstanding on the order.",
                code="exceeds_outstanding",
                details={
                    "product": product_id,
                    "outstanding": str(outstanding),
                    "requested": str(quantity),
                },
            )

    receipt = PurchaseReceipt.objects.create(
        organization_id=order.organization_id,
        order=order,
        received_by=user,
        idempotency_key=idempotency_key,
        note=note,
    )
    apply_stock_changes(
        organization=order.organization,
        user=user,
        changes=[
            StockChange(
                product=lines[product_id].product,
                warehouse=order.warehouse,
                quantity=quantity,
                movement_type=MovementType.PURCHASE_RECEIPT,
                reference_type="purchase_receipt",
                reference_id=receipt.pk,
            )
            for product_id, quantity in requested.items()
        ],
    )
    for product_id, quantity in requested.items():
        line = lines[product_id]
        line.received_quantity += quantity
        line.save(update_fields=["received_quantity"])

    fully_received = all(line.outstanding_quantity == 0 for line in lines.values())
    before = order.status
    order.status = PurchaseStatus.RECEIVED if fully_received else PurchaseStatus.PARTIALLY_RECEIVED
    order.save(update_fields=["status", "updated_at"])
    record(
        organization=order.organization,
        actor=user,
        action=audit_actions.PURCHASE_RECEIVED,
        resource=order,
        changes={"before": {"status": before}, "after": {"status": order.status}},
        metadata={
            "number": order.number,
            "receipt": receipt.pk,
            "lines": {str(pid): str(qty) for pid, qty in requested.items()},
        },
    )
    return order
