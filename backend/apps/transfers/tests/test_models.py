from decimal import Decimal

import pytest
from django.db import IntegrityError

from apps.transfers.tests.factories import StockTransferFactory, StockTransferItemFactory

pytestmark = pytest.mark.django_db


def test_source_and_destination_must_differ_in_database():
    """Required scenario 6 (database level)."""
    transfer = StockTransferFactory()

    with pytest.raises(IntegrityError):
        StockTransferFactory(
            organization=transfer.organization,
            source=transfer.source,
            destination=transfer.source,
        )


def test_item_quantity_must_be_positive():
    with pytest.raises(IntegrityError):
        StockTransferItemFactory(quantity=Decimal("0"))


def test_product_unique_per_transfer():
    item = StockTransferItemFactory()

    with pytest.raises(IntegrityError):
        StockTransferItemFactory(transfer=item.transfer, product=item.product)
