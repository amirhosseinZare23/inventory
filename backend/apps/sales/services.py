"""Sales order workflow.

    DRAFT -> CONFIRMED -> DISPATCHED
    DRAFT | CONFIRMED -> CANCELLED

Stock decreases only on dispatch. Confirming checks that stock is available at that moment
but does not reserve it, so dispatch checks again under a row lock.
"""

from django.db import transaction

from apps.organizations.services import next_number
from apps.sales.models import SalesOrder, SalesOrderItem, SalesStatus
from common.exceptions import InvalidStateError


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
