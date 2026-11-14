"""The inventory engine: the only code that changes stock.

Every change follows the same steps, inside one database transaction:

1. Validate the input (non-zero quantity, same organization, active product and warehouse).
2. Make sure the balance row exists (INSERT ... ON CONFLICT DO NOTHING).
3. Lock the balance row (SELECT ... FOR UPDATE). Other transactions that want to change
   the same product in the same warehouse wait here until this transaction ends.
4. Compute the new quantity and refuse to go below zero.
5. Save the balance and create the immutable StockMovement.

Because of the lock, two requests that both try to sell the last 10 units are executed one
after the other: the second one sees 0 and fails with InsufficientStockError.
"""

from dataclasses import dataclass
from decimal import Decimal
from functools import reduce
from operator import or_

from django.db import IntegrityError, transaction
from django.db.models import Q, Sum

from apps.audit import actions as audit_actions
from apps.audit.services import record
from apps.inventory.models import (
    AdjustmentReason,
    InventoryBalance,
    MovementType,
    StockMovement,
)
from common.exceptions import InsufficientStockError, InvalidOperationError

QUANTITY_STEP = Decimal("0.001")


@dataclass(frozen=True)
class StockChange:
    """One requested change. `quantity` is signed: positive adds, negative removes."""

    product: object
    warehouse: object
    quantity: Decimal
    movement_type: str
    reason: str = ""
    note: str = ""
    reference_type: str = ""
    reference_id: int | None = None


def _validate(organization, change: StockChange) -> None:
    quantity = change.quantity
    if not isinstance(quantity, Decimal):
        raise InvalidOperationError("Quantities must be Decimal values.", code="invalid_quantity")
    if quantity == 0:
        raise InvalidOperationError("The quantity cannot be zero.", code="zero_quantity")
    if quantity != quantity.quantize(QUANTITY_STEP):
        raise InvalidOperationError(
            "Quantities can have at most 3 decimal places.", code="invalid_quantity"
        )
    if change.movement_type not in MovementType.values:
        raise InvalidOperationError("Unknown movement type.", code="invalid_movement_type")
    if not (
        change.product.organization_id == organization.id
        and change.warehouse.organization_id == organization.id
    ):
        # Never mix tenants, even if a caller forgot to validate its input.
        raise InvalidOperationError(
            "The product and the warehouse must belong to the organization.",
            code="wrong_organization",
        )
    if not change.product.is_active:
        raise InvalidOperationError(
            "The product is inactive.",
            code="inactive_product",
            details={"product": change.product.pk},
        )
    if not change.warehouse.is_active:
        raise InvalidOperationError(
            "The warehouse is inactive.",
            code="inactive_warehouse",
            details={"warehouse": change.warehouse.pk},
        )


def _ensure_balances_exist(organization, changes: list[StockChange]) -> None:
    """Create missing balance rows with quantity 0.

    `ignore_conflicts=True` makes PostgreSQL run INSERT ... ON CONFLICT DO NOTHING: if a
    parallel transaction creates the same row first, this insert is skipped instead of
    failing, and the lock in the next step waits for that transaction.
    """
    InventoryBalance.objects.bulk_create(
        [
            InventoryBalance(organization=organization, product=c.product, warehouse=c.warehouse)
            for c in changes
        ],
        ignore_conflicts=True,
    )


@transaction.atomic
def apply_stock_changes(
    *, organization, user, changes: list[StockChange], idempotency_key: str | None = None
) -> list[StockMovement]:
    """Apply several changes in one transaction: either all succeed or none does.

    Rows are locked in a fixed order (product id, warehouse id). If two transactions locked
    the same rows in opposite orders, each could wait for the other forever (a deadlock).

    `idempotency_key` is stored on the movement and is only allowed with a single change.
    """
    if not changes:
        return []
    if idempotency_key and len(changes) != 1:
        raise ValueError("An idempotency key can only be used with a single change.")
    for change in changes:
        _validate(organization, change)

    ordered = sorted(changes, key=lambda c: (c.product.pk, c.warehouse.pk))
    _ensure_balances_exist(organization, ordered)

    pairs = sorted({(c.product.pk, c.warehouse.pk) for c in ordered})
    exact_pairs = reduce(or_, (Q(product_id=p, warehouse_id=w) for p, w in pairs))
    locked = {
        (b.product_id, b.warehouse_id): b
        for b in InventoryBalance.objects.select_for_update()
        .filter(exact_pairs, organization=organization)
        .order_by("product_id", "warehouse_id")
    }

    movements = []
    shortages = []
    # Process in the caller's order so movements appear in a natural sequence.
    for change in changes:
        balance = locked[(change.product.pk, change.warehouse.pk)]
        new_quantity = balance.quantity + change.quantity
        if new_quantity < 0:
            shortages.append(
                {
                    "product": change.product.pk,
                    "sku": change.product.sku,
                    "warehouse": change.warehouse.pk,
                    "available": str(balance.quantity),
                    "requested": str(-change.quantity),
                }
            )
            continue
        balance.quantity = new_quantity
        movements.append(
            {
                "organization": organization,
                "product": change.product,
                "warehouse": change.warehouse,
                "movement_type": change.movement_type,
                "quantity": change.quantity,
                "balance_after": new_quantity,
                "reason": change.reason,
                "note": change.note,
                "reference_type": change.reference_type,
                "reference_id": change.reference_id,
                "idempotency_key": idempotency_key,
                "created_by": user,
            }
        )

    if shortages:
        # Raising inside the atomic block rolls back everything done so far.
        first = shortages[0]
        raise InsufficientStockError(
            f"Not enough stock for product {first['sku']} in warehouse {first['warehouse']}.",
            details={**first, "items": shortages},
        )

    for balance in locked.values():
        balance.save(update_fields=["quantity", "updated_at"])
    created = [StockMovement.objects.create(**data) for data in movements]
    _schedule_low_stock_checks(organization, changes)
    return created


def apply_stock_change(
    *,
    organization,
    product,
    warehouse,
    quantity: Decimal,
    movement_type: str,
    user,
    reason: str = "",
    note: str = "",
    reference_type: str = "",
    reference_id: int | None = None,
    idempotency_key: str | None = None,
) -> StockMovement:
    """Apply one change and return its movement. See `apply_stock_changes`."""
    change = StockChange(
        product=product,
        warehouse=warehouse,
        quantity=quantity,
        movement_type=movement_type,
        reason=reason,
        note=note,
        reference_type=reference_type,
        reference_id=reference_id,
    )
    return apply_stock_changes(
        organization=organization, user=user, changes=[change], idempotency_key=idempotency_key
    )[0]


def increase_stock(*, quantity: Decimal, **kwargs) -> StockMovement:
    """Add a positive quantity."""
    if quantity <= 0:
        raise InvalidOperationError("Use a positive quantity.", code="invalid_quantity")
    return apply_stock_change(quantity=quantity, **kwargs)


def decrease_stock(*, quantity: Decimal, **kwargs) -> StockMovement:
    """Remove a positive quantity."""
    if quantity <= 0:
        raise InvalidOperationError("Use a positive quantity.", code="invalid_quantity")
    return apply_stock_change(quantity=-quantity, **kwargs)


def adjust_stock(
    *,
    organization,
    user,
    product,
    warehouse,
    quantity: Decimal,
    reason: str,
    note: str = "",
    idempotency_key: str | None = None,
) -> tuple[StockMovement, bool]:
    """Manual stock change. Returns (movement, created).

    With an idempotency key, repeating the same request returns the first movement with
    created=False and changes nothing. This makes a client retry after a network error safe.
    """
    if idempotency_key:
        existing = _movement_by_key(organization, idempotency_key)
        if existing is not None:
            return existing, False

    if reason == AdjustmentReason.INITIAL_STOCK:
        movement_type = MovementType.INITIAL
        if quantity <= 0:
            raise InvalidOperationError(
                "Initial stock must be a positive quantity.", code="invalid_quantity"
            )
        if StockMovement.objects.filter(product=product, warehouse=warehouse).exists():
            raise InvalidOperationError(
                "This product already has stock history in this warehouse; use a count "
                "correction instead.",
                code="initial_stock_exists",
            )
    else:
        movement_type = MovementType.ADJUSTMENT

    try:
        # A savepoint: if the insert below fails, only this block is rolled back.
        with transaction.atomic():
            movement = apply_stock_change(
                organization=organization,
                product=product,
                warehouse=warehouse,
                quantity=quantity,
                movement_type=movement_type,
                user=user,
                reason=reason,
                note=note,
                idempotency_key=idempotency_key,
            )
            record(
                organization=organization,
                actor=user,
                action=audit_actions.STOCK_ADJUSTMENT,
                resource=movement,
                changes={
                    "before": {"quantity": str(movement.balance_after - movement.quantity)},
                    "after": {"quantity": str(movement.balance_after)},
                },
                metadata={
                    "product": product.pk,
                    "sku": product.sku,
                    "warehouse": warehouse.pk,
                    "reason": reason,
                },
            )
    except IntegrityError:
        # A parallel request with the same key won the race (unique constraint).
        # Its movement is the result of this request too.
        existing = _movement_by_key(organization, idempotency_key) if idempotency_key else None
        if existing is None:
            raise
        return existing, False
    return movement, True


def _movement_by_key(organization, key: str) -> StockMovement | None:
    return StockMovement.objects.filter(organization=organization, idempotency_key=key).first()


def _schedule_low_stock_checks(organization, changes: list[StockChange]) -> None:
    """Schedule a notification for every product whose total stock (all warehouses) just
    went from at-or-above its minimum to below it.

    The task is sent with transaction.on_commit: if the transaction rolls back, nothing is
    sent, and the worker never runs before the new quantities are committed.
    """
    # Imported here: the notifications app depends on inventory, not the other way round.
    from apps.notifications.tasks import send_low_stock_notification

    delta: dict[int, Decimal] = {}
    for change in changes:
        if change.product.minimum_stock > 0:
            delta[change.product.pk] = delta.get(change.product.pk, Decimal("0")) + change.quantity
    decreased = [product_id for product_id, value in delta.items() if value < 0]
    if not decreased:
        return
    totals = dict(
        InventoryBalance.objects.filter(organization=organization, product_id__in=decreased)
        .values("product_id")
        .annotate(total=Sum("quantity"))
        .values_list("product_id", "total")
    )
    minimums = {c.product.pk: c.product.minimum_stock for c in changes}
    for product_id in decreased:
        after = totals.get(product_id, Decimal("0"))
        before = after - delta[product_id]
        if before >= minimums[product_id] > after:
            transaction.on_commit(lambda pid=product_id: send_low_stock_notification.delay(pid))
