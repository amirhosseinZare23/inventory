import random
from decimal import Decimal
from unittest import mock

import pytest
from django.db.models import Sum

from apps.accounts.tests.factories import UserFactory
from apps.inventory.models import InventoryBalance, MovementType, StockMovement
from apps.inventory.services import (
    StockChange,
    apply_stock_change,
    apply_stock_changes,
    decrease_stock,
    increase_stock,
)
from apps.organizations.tests.factories import OrganizationFactory
from apps.products.tests.factories import ProductFactory
from apps.warehouses.tests.factories import WarehouseFactory
from common.exceptions import InsufficientStockError, InvalidOperationError

pytestmark = pytest.mark.django_db

D = Decimal


@pytest.fixture
def setup(organization):
    return {
        "organization": organization,
        "product": ProductFactory(organization=organization),
        "warehouse": WarehouseFactory(organization=organization),
        "user": UserFactory(),
    }


def _increase(setup, quantity, **extra):
    return increase_stock(
        quantity=D(quantity), movement_type=MovementType.ADJUSTMENT, **setup, **extra
    )


def _decrease(setup, quantity):
    return decrease_stock(quantity=D(quantity), movement_type=MovementType.ADJUSTMENT, **setup)


def _balance(setup):
    return InventoryBalance.objects.get(product=setup["product"], warehouse=setup["warehouse"])


def test_increase_creates_balance_when_missing(setup):
    _increase(setup, "10")

    assert _balance(setup).quantity == D("10")


def test_increase_adds_to_existing_balance(setup):
    _increase(setup, "10")
    _increase(setup, "2.5")

    assert _balance(setup).quantity == D("12.5")


def test_decrease_reduces_balance(setup):
    _increase(setup, "10")
    _decrease(setup, "4")

    assert _balance(setup).quantity == D("6")


def test_decrease_more_than_available_raises_and_changes_nothing(setup):
    _increase(setup, "4")

    with pytest.raises(InsufficientStockError) as info:
        _decrease(setup, "10")

    assert info.value.details["available"] == "4.000"
    assert info.value.details["requested"] == "10"
    assert _balance(setup).quantity == D("4")
    assert StockMovement.objects.count() == 1


def test_decrease_without_balance_row_raises_insufficient_stock(setup):
    with pytest.raises(InsufficientStockError):
        _decrease(setup, "1")

    assert not StockMovement.objects.exists()


@pytest.mark.parametrize("quantity", [D("0"), D("0.0001")])
def test_invalid_quantity_rejected(setup, quantity):
    with pytest.raises(InvalidOperationError):
        apply_stock_change(quantity=quantity, movement_type=MovementType.ADJUSTMENT, **setup)


def test_float_quantity_rejected(setup):
    with pytest.raises(InvalidOperationError):
        apply_stock_change(quantity=1.5, movement_type=MovementType.ADJUSTMENT, **setup)


def test_product_and_warehouse_from_different_organizations_rejected(setup):
    foreign_warehouse = WarehouseFactory(organization=OrganizationFactory())

    with pytest.raises(InvalidOperationError) as info:
        increase_stock(
            quantity=D("1"),
            movement_type=MovementType.ADJUSTMENT,
            **{**setup, "warehouse": foreign_warehouse},
        )

    assert info.value.code == "wrong_organization"


def test_inactive_product_rejected(setup):
    setup["product"].is_active = False
    setup["product"].save()

    with pytest.raises(InvalidOperationError) as info:
        _increase(setup, "1")

    assert info.value.code == "inactive_product"


def test_movement_records_balance_after_and_user(setup):
    _increase(setup, "10")
    movement = _decrease(setup, "3")

    assert movement.quantity == D("-3")
    assert movement.balance_after == D("7")
    assert movement.created_by == setup["user"]
    assert movement.organization == setup["organization"]


def test_failure_after_balance_update_rolls_back(setup):
    """Required scenario 10: a failed transaction must not partially update inventory."""
    _increase(setup, "10")

    with mock.patch.object(StockMovement.objects, "create", side_effect=RuntimeError("boom")):
        with pytest.raises(RuntimeError):
            _decrease(setup, "4")

    assert _balance(setup).quantity == D("10")
    assert StockMovement.objects.count() == 1


def test_sum_of_movements_equals_balance(setup):
    rng = random.Random(42)
    for _ in range(40):
        quantity = D(rng.randint(1, 20))
        try:
            if rng.random() < 0.5:
                _increase(setup, quantity)
            else:
                _decrease(setup, quantity)
        except InsufficientStockError:
            pass

    total = StockMovement.objects.filter(
        product=setup["product"], warehouse=setup["warehouse"]
    ).aggregate(total=Sum("quantity"))["total"]
    assert total == _balance(setup).quantity


def test_apply_stock_changes_is_all_or_nothing(setup):
    organization = setup["organization"]
    other_product = ProductFactory(organization=organization)
    _increase(setup, "5")

    changes = [
        StockChange(setup["product"], setup["warehouse"], D("-2"), MovementType.ADJUSTMENT),
        StockChange(other_product, setup["warehouse"], D("-1"), MovementType.ADJUSTMENT),
    ]
    with pytest.raises(InsufficientStockError) as info:
        apply_stock_changes(organization=organization, user=setup["user"], changes=changes)

    assert _balance(setup).quantity == D("5")
    assert [item["product"] for item in info.value.details["items"]] == [other_product.pk]


def test_apply_stock_changes_handles_two_lines_of_same_product(setup):
    _increase(setup, "5")
    changes = [
        StockChange(setup["product"], setup["warehouse"], D("-2"), MovementType.ADJUSTMENT),
        StockChange(setup["product"], setup["warehouse"], D("-3"), MovementType.ADJUSTMENT),
    ]

    movements = apply_stock_changes(
        organization=setup["organization"], user=setup["user"], changes=changes
    )

    assert [m.balance_after for m in movements] == [D("3"), D("0")]
    assert _balance(setup).quantity == D("0")
