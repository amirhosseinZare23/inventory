import threading
from decimal import Decimal

import pytest
from django.db import connections
from django.db.models import Sum

from apps.accounts.tests.factories import UserFactory
from apps.inventory.models import InventoryBalance, MovementType, StockMovement
from apps.inventory.services import increase_stock
from apps.organizations.models import Role
from apps.organizations.tests.factories import OrganizationFactory
from apps.transfers.models import TransferStatus
from apps.transfers.services import receive_transfer
from apps.transfers.tests.factories import StockTransferFactory, StockTransferItemFactory
from common.exceptions import InvalidStateError

URL = "/api/v1/transfers/"
D = Decimal


def _stock(transfer, product, quantity):
    increase_stock(
        organization=transfer.organization,
        product=product,
        warehouse=transfer.source,
        quantity=D(quantity),
        movement_type=MovementType.ADJUSTMENT,
        user=UserFactory(),
    )


def _qty(product, warehouse):
    balance = InventoryBalance.objects.filter(product=product, warehouse=warehouse).first()
    return balance.quantity if balance else D("0")


def _total(product):
    return InventoryBalance.objects.filter(product=product).aggregate(t=Sum("quantity"))["t"]


@pytest.fixture
def transfer(organization):
    transfer = StockTransferFactory(organization=organization)
    first = StockTransferItemFactory(transfer=transfer, quantity=D("20"))
    second = StockTransferItemFactory(transfer=transfer, quantity=D("5"))
    _stock(transfer, first.product, "100")
    _stock(transfer, second.product, "5")
    return transfer


def _items(transfer):
    return list(transfer.items.order_by("id"))


def _act(client, transfer, action):
    return client.post(f"{URL}{transfer.pk}/{action}/")


@pytest.mark.django_db
def test_ship_decreases_source_only(org_client, transfer):
    first, _ = _items(transfer)

    response = _act(org_client(Role.OPERATOR), transfer, "ship")

    assert response.status_code == 200
    assert response.json()["status"] == "IN_TRANSIT"
    assert _qty(first.product, transfer.source) == D("80")
    assert _qty(first.product, transfer.destination) == D("0")


@pytest.mark.django_db
def test_receive_increases_destination(org_client, transfer):
    first, _ = _items(transfer)
    client = org_client(Role.OPERATOR)
    _act(client, transfer, "ship")

    body = _act(client, transfer, "receive").json()

    assert body["status"] == "RECEIVED"
    assert body["received_by"] == client.user.pk
    assert _qty(first.product, transfer.destination) == D("20")


@pytest.mark.django_db
def test_total_stock_is_unchanged_after_ship_and_receive(org_client, transfer):
    first, _ = _items(transfer)
    client = org_client(Role.OPERATOR)

    _act(client, transfer, "ship")
    in_transit_total = _total(first.product)
    _act(client, transfer, "receive")

    assert in_transit_total == D("80")  # 20 units are on the road
    assert _total(first.product) == D("100")


@pytest.mark.django_db
def test_ship_with_insufficient_stock_returns_409_and_changes_nothing(org_client, transfer):
    _, second = _items(transfer)
    second.quantity = D("6")  # only 5 in the source
    second.save()
    first = _items(transfer)[0]

    response = _act(org_client(Role.OPERATOR), transfer, "ship")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "insufficient_stock"
    assert _qty(first.product, transfer.source) == D("100")  # atomic: first line untouched
    transfer.refresh_from_db()
    assert transfer.status == TransferStatus.DRAFT


@pytest.mark.django_db
def test_receive_twice_returns_409(org_client, transfer):
    """Required scenario 7: a transfer cannot be received twice."""
    first, _ = _items(transfer)
    client = org_client(Role.OPERATOR)
    _act(client, transfer, "ship")
    _act(client, transfer, "receive")

    response = _act(client, transfer, "receive")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "invalid_state"
    assert _qty(first.product, transfer.destination) == D("20")


@pytest.mark.django_db
def test_receive_draft_returns_409(org_client, transfer):
    assert _act(org_client(Role.OPERATOR), transfer, "receive").status_code == 409


@pytest.mark.django_db
def test_cancel_draft_changes_no_stock(org_client, transfer):
    before = StockMovement.objects.count()

    response = _act(org_client(Role.MANAGER), transfer, "cancel")

    assert response.json()["status"] == "CANCELLED"
    assert StockMovement.objects.count() == before


@pytest.mark.django_db
def test_cancel_in_transit_returns_stock_to_source(org_client, transfer):
    first, _ = _items(transfer)
    _act(org_client(Role.OPERATOR), transfer, "ship")

    response = _act(org_client(Role.MANAGER), transfer, "cancel")

    assert response.status_code == 200
    assert _qty(first.product, transfer.source) == D("100")
    returns = StockMovement.objects.filter(movement_type=MovementType.TRANSFER_RETURN)
    assert returns.count() == 2
    # History is kept: the TRANSFER_OUT movements still exist next to the returns.
    assert StockMovement.objects.filter(movement_type=MovementType.TRANSFER_OUT).count() == 2


@pytest.mark.django_db
def test_cancel_received_returns_409(org_client, transfer):
    client = org_client(Role.OWNER)
    _act(client, transfer, "ship")
    _act(client, transfer, "receive")

    assert _act(client, transfer, "cancel").status_code == 409


@pytest.mark.django_db
def test_movements_reference_the_transfer(org_client, transfer):
    client = org_client(Role.OPERATOR)
    _act(client, transfer, "ship")
    _act(client, transfer, "receive")

    refs = set(
        StockMovement.objects.filter(
            movement_type__in=[MovementType.TRANSFER_OUT, MovementType.TRANSFER_IN]
        ).values_list("reference_type", "reference_id")
    )
    assert refs == {("stock_transfer", transfer.pk)}


@pytest.mark.django_db
def test_operator_cannot_cancel(org_client, transfer):
    assert _act(org_client(Role.OPERATOR), transfer, "cancel").status_code == 403


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_concurrent_double_receive():
    organization = OrganizationFactory()
    transfer = StockTransferFactory(organization=organization, status=TransferStatus.IN_TRANSIT)
    item = StockTransferItemFactory(transfer=transfer, quantity=D("20"))
    user = UserFactory()
    barrier = threading.Barrier(2)
    results = []

    def receive():
        try:
            barrier.wait()
            receive_transfer(transfer=transfer, user=user)
            results.append("ok")
        except InvalidStateError:
            results.append("invalid_state")
        finally:
            connections.close_all()

    threads = [threading.Thread(target=receive) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(results) == ["invalid_state", "ok"]
    assert _qty(item.product, transfer.destination) == D("20")
