"""Stock transfer workflow.

    DRAFT --ship--> IN_TRANSIT --receive--> RECEIVED
    DRAFT --cancel--> CANCELLED
    IN_TRANSIT --cancel--> CANCELLED   (the stock returns to the source warehouse)

A mistake after receiving is corrected with a new transfer in the opposite direction;
history is never edited.
"""

from django.db import transaction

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
