"""Sales order workflow.

    DRAFT -> CONFIRMED -> DISPATCHED
    DRAFT | CONFIRMED -> CANCELLED

Stock decreases only on dispatch. Confirming checks that stock is available at that moment
but does not reserve it, so dispatch checks again under a row lock.
"""

from django.db import transaction
from django.utils import timezone

from apps.audit import actions as audit_actions
from apps.audit.services import record
from apps.inventory.models import MovementType
from apps.inventory.selectors import available_quantities
from apps.inventory.services import StockChange, apply_stock_changes
from apps.organizations.services import next_number
from apps.sales.models import SalesOrder, SalesOrderItem, SalesStatus
from common.exceptions import InsufficientStockError, InvalidStateError


def _ensure_status(order: SalesOrder, allowed: set[str]) -> None:
    if order.status not in allowed:
        raise InvalidStateError(
            f"This action is not allowed while the order is {order.status}.",
            details={"current": order.status, "allowed": sorted(allowed)},
        )


def _lock(order: SalesOrder) -> SalesOrder:
    return SalesOrder.objects.select_for_update().get(pk=order.pk)


def _create_items(order: SalesOrder, items: list[dict]) -> None:
    SalesOrderItem.objects.bulk_create(
        [
            SalesOrderItem(
                order=order,
                product=item["product"],
                quantity=item["quantity"],
                # The price is copied onto the line, so later price changes do not affect it.
                unit_price=item.get("unit_price", item["product"].selling_price),
            )
            for item in items
        ]
    )


@transaction.atomic
def create_sales_order(
    *, organization, user, customer, warehouse, items: list[dict], note: str = ""
) -> SalesOrder:
    order = SalesOrder.objects.create(
        organization=organization,
        number=next_number(organization=organization, key="SO"),
        customer=customer,
        warehouse=warehouse,
        note=note,
        created_by=user,
    )
    _create_items(order, items)
    return order


@transaction.atomic
def update_sales_order(*, order: SalesOrder, items: list[dict] | None = None, **fields):
    order = _lock(order)
    _ensure_status(order, {SalesStatus.DRAFT})
    for name, value in fields.items():
        setattr(order, name, value)
    order.save()
    if items is not None:
        order.items.all().delete()
        _create_items(order, items)
    return order


TRANSITIONS = {
    "confirm": ({SalesStatus.DRAFT}, SalesStatus.CONFIRMED),
    "cancel": ({SalesStatus.DRAFT, SalesStatus.CONFIRMED}, SalesStatus.CANCELLED),
    "dispatch": ({SalesStatus.CONFIRMED}, SalesStatus.DISPATCHED),
}


def _shortages(order: SalesOrder) -> list[dict]:
    items = list(order.items.select_related("product"))
    available = available_quantities(
        organization=order.organization,
        warehouse=order.warehouse,
        product_ids=[item.product_id for item in items],
    )
    return [
        {
            "product": item.product_id,
            "sku": item.product.sku,
            "warehouse": order.warehouse_id,
            "available": str(available[item.product_id]),
            "requested": str(item.quantity),
        }
        for item in items
        if item.quantity > available[item.product_id]
    ]


@transaction.atomic
def confirm_order(*, order: SalesOrder, user) -> SalesOrder:
    """Check that every line is available in the order's warehouse now. Nothing is reserved."""
    order = _lock(order)
    allowed, target = TRANSITIONS["confirm"]
    _ensure_status(order, allowed)
    shortages = _shortages(order)
    if shortages:
        raise InsufficientStockError(
            "Some products do not have enough stock in the warehouse.",
            details={"items": shortages},
        )
    order.status = target
    order.confirmed_by = user
    order.confirmed_at = timezone.now()
    order.save()
    _audit(order, user, audit_actions.SALE_CONFIRMED, before=SalesStatus.DRAFT)
    return order


@transaction.atomic
def cancel_order(*, order: SalesOrder, user) -> SalesOrder:
    order = _lock(order)
    allowed, target = TRANSITIONS["cancel"]
    _ensure_status(order, allowed)
    before = order.status
    order.status = target
    order.save()
    _audit(order, user, audit_actions.SALE_CANCELLED, before=before)
    return order


@transaction.atomic
def dispatch_order(*, order: SalesOrder, user) -> SalesOrder:
    """Send the goods: decrease stock for every line in one transaction.

    The status is checked on the locked order row, so a retried or duplicated dispatch
    request gets InvalidStateError instead of decreasing stock twice. If any line is short,
    nothing is dispatched and the order stays CONFIRMED.
    """
    order = _lock(order)
    allowed, target = TRANSITIONS["dispatch"]
    _ensure_status(order, allowed)
    items = list(order.items.select_related("product"))
    apply_stock_changes(
        organization=order.organization,
        user=user,
        changes=[
            StockChange(
                product=item.product,
                warehouse=order.warehouse,
                quantity=-item.quantity,
                movement_type=MovementType.SALE_DISPATCH,
                reference_type="sales_order",
                reference_id=order.pk,
            )
            for item in items
        ],
    )
    order.status = target
    order.dispatched_by = user
    order.dispatched_at = timezone.now()
    order.save()
    _audit(order, user, audit_actions.SALE_DISPATCHED, before=SalesStatus.CONFIRMED)
    return order


def _audit(order: SalesOrder, user, action: str, before: str) -> None:
    record(
        organization=order.organization,
        actor=user,
        action=action,
        resource=order,
        changes={"before": {"status": before}, "after": {"status": order.status}},
        metadata={"number": order.number},
    )
