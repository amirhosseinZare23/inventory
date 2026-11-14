"""Stock transfer workflow.

    DRAFT --ship--> IN_TRANSIT --receive--> RECEIVED
    DRAFT --cancel--> CANCELLED
    IN_TRANSIT --cancel--> CANCELLED   (the stock returns to the source warehouse)

A mistake after receiving is corrected with a new transfer in the opposite direction;
history is never edited.
"""

from django.db import transaction
from django.utils import timezone

from apps.audit import actions as audit_actions
from apps.audit.services import record
from apps.inventory.models import MovementType
from apps.inventory.services import StockChange, apply_stock_changes
from apps.organizations.services import next_number
from apps.transfers.models import StockTransfer, StockTransferItem, TransferStatus
from common.exceptions import InvalidStateError


def _ensure_status(transfer: StockTransfer, allowed: set[str]) -> None:
    if transfer.status not in allowed:
        raise InvalidStateError(
            f"This action is not allowed while the transfer is {transfer.status}.",
            details={"current": transfer.status, "allowed": sorted(allowed)},
        )


def _lock(transfer: StockTransfer) -> StockTransfer:
    return StockTransfer.objects.select_for_update().get(pk=transfer.pk)


def _create_items(transfer: StockTransfer, items: list[dict]) -> None:
    StockTransferItem.objects.bulk_create(
        [
            StockTransferItem(transfer=transfer, product=item["product"], quantity=item["quantity"])
            for item in items
        ]
    )


@transaction.atomic
def create_transfer(
    *, organization, user, source, destination, items: list[dict], note: str = ""
) -> StockTransfer:
    transfer = StockTransfer.objects.create(
        organization=organization,
        number=next_number(organization=organization, key="TR"),
        source=source,
        destination=destination,
        note=note,
        created_by=user,
    )
    _create_items(transfer, items)
    return transfer


@transaction.atomic
def update_transfer(*, transfer: StockTransfer, items: list[dict] | None = None, **fields):
    transfer = _lock(transfer)
    _ensure_status(transfer, {TransferStatus.DRAFT})
    for name, value in fields.items():
        setattr(transfer, name, value)
    transfer.save()
    if items is not None:
        transfer.items.all().delete()
        _create_items(transfer, items)
    return transfer


def _move(transfer: StockTransfer, user, *, warehouse, sign: int, movement_type: str) -> None:
    apply_stock_changes(
        organization=transfer.organization,
        user=user,
        changes=[
            StockChange(
                product=item.product,
                warehouse=warehouse,
                quantity=sign * item.quantity,
                movement_type=movement_type,
                reference_type="stock_transfer",
                reference_id=transfer.pk,
            )
            for item in transfer.items.select_related("product")
        ],
    )


@transaction.atomic
def ship_transfer(*, transfer: StockTransfer, user) -> StockTransfer:
    """Take the goods out of the source warehouse. All lines or none."""
    transfer = _lock(transfer)
    _ensure_status(transfer, {TransferStatus.DRAFT})
    _move(
        transfer, user, warehouse=transfer.source, sign=-1, movement_type=MovementType.TRANSFER_OUT
    )
    transfer.status = TransferStatus.IN_TRANSIT
    transfer.shipped_by = user
    transfer.shipped_at = timezone.now()
    transfer.save()
    _audit(transfer, user, audit_actions.TRANSFER_SHIPPED, before=TransferStatus.DRAFT)
    return transfer


@transaction.atomic
def receive_transfer(*, transfer: StockTransfer, user) -> StockTransfer:
    """Put the goods into the destination warehouse. The status check on the locked row
    makes a second receive fail instead of adding the stock twice."""
    transfer = _lock(transfer)
    _ensure_status(transfer, {TransferStatus.IN_TRANSIT})
    _move(
        transfer,
        user,
        warehouse=transfer.destination,
        sign=1,
        movement_type=MovementType.TRANSFER_IN,
    )
    transfer.status = TransferStatus.RECEIVED
    transfer.received_by = user
    transfer.received_at = timezone.now()
    transfer.save()
    _audit(transfer, user, audit_actions.TRANSFER_RECEIVED, before=TransferStatus.IN_TRANSIT)
    return transfer


@transaction.atomic
def cancel_transfer(*, transfer: StockTransfer, user) -> StockTransfer:
    """Cancel a draft, or bring in-transit goods back to the source with new movements."""
    transfer = _lock(transfer)
    _ensure_status(transfer, {TransferStatus.DRAFT, TransferStatus.IN_TRANSIT})
    if transfer.status == TransferStatus.IN_TRANSIT:
        _move(
            transfer,
            user,
            warehouse=transfer.source,
            sign=1,
            movement_type=MovementType.TRANSFER_RETURN,
        )
    transfer.status = TransferStatus.CANCELLED
    transfer.save()
    return transfer


def _audit(transfer: StockTransfer, user, action: str, before: str) -> None:
    record(
        organization=transfer.organization,
        actor=user,
        action=action,
        resource=transfer,
        changes={"before": {"status": before}, "after": {"status": transfer.status}},
        metadata={"number": transfer.number},
    )
