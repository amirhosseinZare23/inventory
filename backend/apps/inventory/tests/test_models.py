from decimal import Decimal

import pytest
from django.db import IntegrityError

from apps.inventory.models import StockMovement
from apps.inventory.tests.factories import InventoryBalanceFactory, StockMovementFactory
from common.exceptions import ImmutableRecordError

pytestmark = pytest.mark.django_db


def test_balance_unique_per_product_and_warehouse():
    balance = InventoryBalanceFactory()

    with pytest.raises(IntegrityError):
        InventoryBalanceFactory(
            organization=balance.organization, product=balance.product, warehouse=balance.warehouse
        )


def test_balance_cannot_be_negative():
    with pytest.raises(IntegrityError):
        InventoryBalanceFactory(quantity=Decimal("-1"))


def test_movement_quantity_cannot_be_zero():
    with pytest.raises(IntegrityError):
        StockMovementFactory(quantity=Decimal("0"))


def test_movement_cannot_be_updated():
    """Required scenario 8: a posted movement cannot be modified."""
    movement = StockMovementFactory()
    movement.quantity = Decimal("999")

    with pytest.raises(ImmutableRecordError):
        movement.save()

    movement.refresh_from_db()
    assert movement.quantity == Decimal("1")


def test_movement_cannot_be_deleted():
    movement = StockMovementFactory()

    with pytest.raises(ImmutableRecordError):
        movement.delete()

    assert StockMovement.objects.filter(pk=movement.pk).exists()


def test_movement_queryset_update_and_delete_are_blocked():
    StockMovementFactory()

    with pytest.raises(ImmutableRecordError):
        StockMovement.objects.all().update(quantity=Decimal("5"))
    with pytest.raises(ImmutableRecordError):
        StockMovement.objects.all().delete()
