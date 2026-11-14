from decimal import Decimal

import pytest

from apps.accounts.tests.factories import UserFactory
from apps.inventory.models import MovementType, StockMovement
from apps.inventory.services import increase_stock
from apps.organizations.models import Role
from apps.sales.models import SalesStatus
from apps.sales.tests.factories import SalesOrderFactory, SalesOrderItemFactory
from apps.warehouses.tests.factories import WarehouseFactory

pytestmark = pytest.mark.django_db

URL = "/api/v1/sales/"
D = Decimal


def _stock(order, product, quantity, warehouse=None):
    increase_stock(
        organization=order.organization,
        product=product,
        warehouse=warehouse or order.warehouse,
        quantity=D(quantity),
        movement_type=MovementType.ADJUSTMENT,
        user=UserFactory(),
    )


@pytest.fixture
def order(organization):
    order = SalesOrderFactory(organization=organization)
    SalesOrderItemFactory(order=order, quantity=D("10"))
    SalesOrderItemFactory(order=order, quantity=D("5"))
    return order


def _lines(order):
    return list(order.items.order_by("id"))


def test_confirm_with_enough_stock_sets_confirmed(org_client, order):
    for line in _lines(order):
        _stock(order, line.product, "20")
    client = org_client(Role.MANAGER)

    body = client.post(f"{URL}{order.pk}/confirm/").json()

    assert body["status"] == "CONFIRMED"
    assert body["confirmed_by"] == client.user.pk


def test_confirm_with_insufficient_stock_returns_409_listing_all_short_items(org_client, order):
    first, second = _lines(order)
    _stock(order, first.product, "3")

    response = org_client(Role.MANAGER).post(f"{URL}{order.pk}/confirm/")

    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "insufficient_stock"
    short = {item["product"]: item for item in error["details"]["items"]}
    assert set(short) == {first.product_id, second.product_id}
    assert short[first.product_id]["available"] == "3.000"
    assert short[second.product_id]["available"] == "0"
    order.refresh_from_db()
    assert order.status == SalesStatus.DRAFT


def test_confirm_checks_only_the_order_warehouse(org_client, order, organization):
    elsewhere = WarehouseFactory(organization=organization)
    for line in _lines(order):
        _stock(order, line.product, "100", warehouse=elsewhere)

    response = org_client(Role.MANAGER).post(f"{URL}{order.pk}/confirm/")

    assert response.status_code == 409


def test_confirm_does_not_change_stock(org_client, order):
    for line in _lines(order):
        _stock(order, line.product, "20")
    before = StockMovement.objects.count()

    org_client(Role.MANAGER).post(f"{URL}{order.pk}/confirm/")

    assert StockMovement.objects.count() == before


@pytest.mark.parametrize("status", ["DRAFT", "CONFIRMED"])
def test_cancel_from_draft_and_confirmed(org_client, organization, status):
    order = SalesOrderFactory(organization=organization, status=status)

    response = org_client(Role.MANAGER).post(f"{URL}{order.pk}/cancel/")

    assert response.status_code == 200
    assert response.json()["status"] == "CANCELLED"


@pytest.mark.parametrize("status", ["DISPATCHED", "CANCELLED"])
def test_cancel_finished_order_returns_409(org_client, organization, status):
    order = SalesOrderFactory(organization=organization, status=status)

    assert org_client(Role.MANAGER).post(f"{URL}{order.pk}/cancel/").status_code == 409


def test_operator_cannot_confirm(org_client, order):
    assert org_client(Role.OPERATOR).post(f"{URL}{order.pk}/confirm/").status_code == 403
