import threading
from decimal import Decimal
from unittest import mock

import pytest
from django.db import connections

from apps.accounts.tests.factories import UserFactory
from apps.inventory.models import InventoryBalance, MovementType, StockMovement
from apps.inventory.services import increase_stock
from apps.organizations.models import Role
from apps.organizations.tests.factories import OrganizationFactory
from apps.products.tests.factories import ProductFactory
from apps.sales.models import SalesOrder, SalesStatus
from apps.sales.services import dispatch_order
from apps.sales.tests.factories import SalesOrderFactory, SalesOrderItemFactory
from apps.warehouses.tests.factories import WarehouseFactory
from common.exceptions import InsufficientStockError, InvalidStateError

URL = "/api/v1/sales/"
D = Decimal


def _stock(organization, product, warehouse, quantity):
    increase_stock(
        organization=organization,
        product=product,
        warehouse=warehouse,
        quantity=D(quantity),
        movement_type=MovementType.ADJUSTMENT,
        user=UserFactory(),
    )


def _balance(product, warehouse):
    return InventoryBalance.objects.get(product=product, warehouse=warehouse).quantity


@pytest.fixture
def confirmed(organization):
    order = SalesOrderFactory(organization=organization, status=SalesStatus.CONFIRMED)
    first = SalesOrderItemFactory(order=order, quantity=D("10"))
    second = SalesOrderItemFactory(order=order, quantity=D("5"))
    _stock(organization, first.product, order.warehouse, "100")
    _stock(organization, second.product, order.warehouse, "5")
    return order, first, second


@pytest.mark.django_db
def test_dispatch_decreases_stock_and_sets_dispatched(org_client, confirmed):
    order, first, second = confirmed

    response = org_client(Role.OPERATOR).post(f"{URL}{order.pk}/dispatch/")

    assert response.status_code == 200, response.content
    assert response.json()["status"] == "DISPATCHED"
    assert _balance(first.product, order.warehouse) == D("90")
    assert _balance(second.product, order.warehouse) == D("0")


@pytest.mark.django_db
def test_dispatch_records_user_and_time(org_client, confirmed):
    order = confirmed[0]
    client = org_client(Role.OPERATOR)

    body = client.post(f"{URL}{order.pk}/dispatch/").json()

    assert body["dispatched_by"] == client.user.pk
    assert body["dispatched_by_email"] == client.user.email
    assert body["dispatched_at"] is not None


@pytest.mark.django_db
def test_dispatch_creates_movements_referencing_order(org_client, confirmed):
    order = confirmed[0]

    org_client(Role.OPERATOR).post(f"{URL}{order.pk}/dispatch/")

    movements = StockMovement.objects.filter(movement_type=MovementType.SALE_DISPATCH)
    assert movements.count() == 2
    assert set(movements.values_list("reference_type", "reference_id")) == {
        ("sales_order", order.pk)
    }
    assert all(m.quantity < 0 for m in movements)


@pytest.mark.django_db
def test_dispatch_more_than_available_returns_409_and_changes_nothing(org_client, organization):
    """Required scenario 5: a sales order cannot dispatch more than the available stock."""
    order = SalesOrderFactory(organization=organization, status=SalesStatus.CONFIRMED)
    line = SalesOrderItemFactory(order=order, quantity=D("10"))
    _stock(organization, line.product, order.warehouse, "4")

    response = org_client(Role.OPERATOR).post(f"{URL}{order.pk}/dispatch/")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "insufficient_stock"
    assert _balance(line.product, order.warehouse) == D("4")
    order.refresh_from_db()
    assert order.status == SalesStatus.CONFIRMED


@pytest.mark.django_db
def test_dispatch_is_atomic_when_second_item_is_short(org_client, confirmed):
    order, first, second = confirmed
    second.quantity = D("6")  # only 5 in stock
    second.save()

    response = org_client(Role.OPERATOR).post(f"{URL}{order.pk}/dispatch/")

    assert response.status_code == 409
    assert _balance(first.product, order.warehouse) == D("100")
    assert not StockMovement.objects.filter(movement_type=MovementType.SALE_DISPATCH).exists()


@pytest.mark.django_db
def test_dispatch_is_rolled_back_when_saving_status_fails(confirmed):
    order, first, _ = confirmed

    with mock.patch.object(SalesOrder, "save", side_effect=RuntimeError("boom")):
        with pytest.raises(RuntimeError):
            dispatch_order(order=order, user=UserFactory())

    assert _balance(first.product, order.warehouse) == D("100")


@pytest.mark.django_db
def test_dispatch_twice_returns_409(org_client, confirmed):
    order = confirmed[0]
    client = org_client(Role.OPERATOR)
    client.post(f"{URL}{order.pk}/dispatch/")

    response = client.post(f"{URL}{order.pk}/dispatch/")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "invalid_state"
    assert _balance(confirmed[1].product, order.warehouse) == D("90")


@pytest.mark.django_db
def test_dispatch_draft_returns_409(org_client, organization):
    order = SalesOrderFactory(organization=organization)
    SalesOrderItemFactory(order=order)

    assert org_client(Role.OPERATOR).post(f"{URL}{order.pk}/dispatch/").status_code == 409


@pytest.mark.django_db
def test_viewer_cannot_dispatch(org_client, confirmed):
    assert org_client(Role.VIEWER).post(f"{URL}{confirmed[0].pk}/dispatch/").status_code == 403


def _run_in_parallel(functions):
    barrier = threading.Barrier(len(functions))
    results = [None] * len(functions)

    def worker(index):
        try:
            barrier.wait()
            functions[index]()
            results[index] = "ok"
        except Exception as exc:  # noqa: BLE001
            results[index] = type(exc)
        finally:
            connections.close_all()

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(len(functions))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return results


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_concurrent_dispatch_of_two_orders_for_last_stock():
    organization = OrganizationFactory()
    product = ProductFactory(organization=organization)
    warehouse = WarehouseFactory(organization=organization)
    _stock(organization, product, warehouse, "10")
    orders = []
    for _ in range(2):
        order = SalesOrderFactory(
            organization=organization, warehouse=warehouse, status=SalesStatus.CONFIRMED
        )
        SalesOrderItemFactory(order=order, product=product, quantity=D("10"))
        orders.append(order)
    user = UserFactory()

    results = _run_in_parallel([lambda o=o: dispatch_order(order=o, user=user) for o in orders])

    assert sorted(map(str, results)) == sorted(["ok", str(InsufficientStockError)])
    assert _balance(product, warehouse) == D("0")


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_concurrent_double_dispatch_of_same_order():
    organization = OrganizationFactory()
    product = ProductFactory(organization=organization)
    warehouse = WarehouseFactory(organization=organization)
    _stock(organization, product, warehouse, "50")
    order = SalesOrderFactory(
        organization=organization, warehouse=warehouse, status=SalesStatus.CONFIRMED
    )
    SalesOrderItemFactory(order=order, product=product, quantity=D("10"))
    user = UserFactory()

    results = _run_in_parallel([lambda: dispatch_order(order=order, user=user)] * 2)

    assert sorted(map(str, results)) == sorted(["ok", str(InvalidStateError)])
    assert _balance(product, warehouse) == D("40")
