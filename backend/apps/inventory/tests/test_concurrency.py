"""Real parallel transactions against PostgreSQL.

Normal tests run inside one transaction that is rolled back at the end, so a second thread
could not see their data. `django_db(transaction=True)` commits for real and empties the
tables afterwards. Each thread uses its own database connection and must close it.
"""

import threading
from decimal import Decimal

import pytest
from django.db import close_old_connections, connections
from django.db.models import Sum

from apps.accounts.tests.factories import UserFactory
from apps.inventory.models import InventoryBalance, MovementType, StockMovement
from apps.inventory.services import adjust_stock, decrease_stock, increase_stock
from apps.organizations.tests.factories import OrganizationFactory
from apps.products.tests.factories import ProductFactory
from apps.warehouses.tests.factories import WarehouseFactory
from common.exceptions import InsufficientStockError

pytestmark = [pytest.mark.django_db(transaction=True), pytest.mark.concurrency]

D = Decimal


@pytest.fixture
def stock():
    organization = OrganizationFactory()
    return {
        "organization": organization,
        "product": ProductFactory(organization=organization),
        "warehouse": WarehouseFactory(organization=organization),
        "user": UserFactory(),
    }


def run_in_parallel(target, count):
    """Start `count` threads that call target(index) at the same moment.
    Returns each thread's result or the class of the exception it raised."""
    barrier = threading.Barrier(count)
    results = [None] * count

    def worker(index):
        close_old_connections()
        try:
            barrier.wait()
            results[index] = target(index)
        except Exception as exc:  # noqa: BLE001 - the test inspects the exception type
            results[index] = type(exc)
        finally:
            connections.close_all()

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return results


def _increase(stock, quantity):
    return increase_stock(quantity=D(quantity), movement_type=MovementType.ADJUSTMENT, **stock)


def _decrease(stock, quantity):
    return decrease_stock(quantity=D(quantity), movement_type=MovementType.SALE_DISPATCH, **stock)


def _balance(stock):
    return InventoryBalance.objects.get(product=stock["product"], warehouse=stock["warehouse"])


def test_two_concurrent_decreases_do_not_oversell(stock):
    """Required scenario 9: two simultaneous sales of the last 10 units."""
    _increase(stock, "10")

    results = run_in_parallel(lambda i: _decrease(stock, "10"), 2)

    successes = [r for r in results if r is not InsufficientStockError]
    assert len(successes) == 1
    assert results.count(InsufficientStockError) == 1
    assert _balance(stock).quantity == D("0")


def test_many_concurrent_decreases(stock):
    _increase(stock, "10")

    results = run_in_parallel(lambda i: _decrease(stock, "1"), 20)

    assert results.count(InsufficientStockError) == 10
    assert _balance(stock).quantity == D("0")
    assert StockMovement.objects.filter(movement_type=MovementType.SALE_DISPATCH).count() == 10


def test_concurrent_first_increase_creates_single_balance_row(stock):
    run_in_parallel(lambda i: _increase(stock, "1"), 5)

    balances = InventoryBalance.objects.filter(
        product=stock["product"], warehouse=stock["warehouse"]
    )
    assert balances.count() == 1
    assert balances.get().quantity == D("5")


def test_concurrent_adjustments_with_same_idempotency_key_apply_once(stock):
    def adjust(_):
        movement, created = adjust_stock(
            organization=stock["organization"],
            user=stock["user"],
            product=stock["product"],
            warehouse=stock["warehouse"],
            quantity=D("7"),
            reason="COUNT_CORRECTION",
            idempotency_key="same-key-for-all",
        )
        return movement.pk

    results = run_in_parallel(adjust, 5)

    assert len(set(results)) == 1, results  # every request returned the same movement
    assert _balance(stock).quantity == D("7")
    assert StockMovement.objects.count() == 1


def test_invariant_holds_after_concurrent_mixed_operations(stock):
    _increase(stock, "50")

    def mixed(index):
        return _increase(stock, "3") if index % 2 else _decrease(stock, "7")

    run_in_parallel(mixed, 16)

    total = StockMovement.objects.filter(
        product=stock["product"], warehouse=stock["warehouse"]
    ).aggregate(total=Sum("quantity"))["total"]
    assert total == _balance(stock).quantity
    assert _balance(stock).quantity >= 0
