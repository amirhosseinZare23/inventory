from decimal import Decimal
from unittest import mock

import pytest

from apps.inventory.models import InventoryBalance, MovementType, StockMovement
from apps.organizations.models import Role
from apps.products.tests.factories import ProductFactory
from apps.purchases.models import PurchaseReceipt, PurchaseStatus
from apps.purchases.tests.factories import PurchaseOrderFactory, PurchaseOrderItemFactory

pytestmark = pytest.mark.django_db

URL = "/api/v1/purchases/"
D = Decimal


@pytest.fixture
def order(organization):
    order = PurchaseOrderFactory(organization=organization, status=PurchaseStatus.APPROVED)
    PurchaseOrderItemFactory(order=order, quantity=D("100"))
    PurchaseOrderItemFactory(order=order, quantity=D("10"))
    return order


def _lines(order):
    return list(order.items.order_by("id"))


def _receive(client, order, body=None, **headers):
    return client.post(f"{URL}{order.pk}/receive/", body or {}, format="json", **headers)


def _stock(order, line):
    balance = InventoryBalance.objects.filter(
        product=line.product, warehouse=order.warehouse
    ).first()
    return balance.quantity if balance else D("0")


def test_full_receive_increases_stock_and_sets_received(org_client, order):
    response = _receive(org_client(Role.OPERATOR), order)

    assert response.status_code == 200, response.content
    assert response.json()["status"] == "RECEIVED"
    first, second = _lines(order)
    assert _stock(order, first) == D("100")
    assert _stock(order, second) == D("10")


def test_partial_receive_sets_partially_received(org_client, order):
    first, _ = _lines(order)

    body = _receive(
        org_client(Role.OPERATOR),
        order,
        {"items": [{"product": first.product_id, "quantity": "40"}]},
    ).json()

    assert body["status"] == "PARTIALLY_RECEIVED"
    line = next(i for i in body["items"] if i["product"] == first.product_id)
    assert line["received_quantity"] == "40.000"
    assert line["outstanding_quantity"] == "60.000"
    assert _stock(order, first) == D("40")


def test_second_partial_receive_completes_order(org_client, order):
    first, second = _lines(order)
    client = org_client(Role.OPERATOR)
    _receive(client, order, {"items": [{"product": first.product_id, "quantity": "40"}]})

    body = _receive(
        client,
        order,
        {
            "items": [
                {"product": first.product_id, "quantity": "60"},
                {"product": second.product_id, "quantity": "10"},
            ]
        },
    ).json()

    assert body["status"] == "RECEIVED"
    assert len(body["receipts"]) == 2
    assert _stock(order, first) == D("100")


def test_receive_without_items_receives_all_outstanding(org_client, order):
    first, second = _lines(order)
    client = org_client(Role.OPERATOR)
    _receive(client, order, {"items": [{"product": first.product_id, "quantity": "30"}]})

    body = _receive(client, order).json()

    assert body["status"] == "RECEIVED"
    assert _stock(order, first) == D("100")
    assert _stock(order, second) == D("10")


def test_receive_more_than_outstanding_returns_400(org_client, order):
    first, _ = _lines(order)

    response = _receive(
        org_client(Role.OPERATOR),
        order,
        {"items": [{"product": first.product_id, "quantity": "101"}]},
    )

    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "exceeds_outstanding"
    assert error["details"] == {
        "product": first.product_id,
        "outstanding": "100.000",
        "requested": "101.000",
    }
    assert not StockMovement.objects.exists()


def test_receive_product_not_on_order_returns_400(org_client, order, organization):
    stranger = ProductFactory(organization=organization)

    response = _receive(
        org_client(Role.OPERATOR), order, {"items": [{"product": stranger.pk, "quantity": "1"}]}
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "product_not_on_order"


@pytest.mark.parametrize("status", ["DRAFT", "SUBMITTED", "RECEIVED", "REJECTED", "CANCELLED"])
def test_receive_in_wrong_status_returns_409(org_client, organization, status):
    order = PurchaseOrderFactory(organization=organization, status=status)
    PurchaseOrderItemFactory(order=order)

    response = _receive(org_client(Role.OPERATOR), order)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "invalid_state"


def test_receive_creates_movements_referencing_receipt(org_client, order):
    _receive(org_client(Role.OPERATOR), order)

    receipt = PurchaseReceipt.objects.get(order=order)
    movements = StockMovement.objects.filter(reference_type="purchase_receipt")
    assert movements.count() == 2
    assert set(movements.values_list("reference_id", flat=True)) == {receipt.pk}
    assert set(movements.values_list("movement_type", flat=True)) == {MovementType.PURCHASE_RECEIPT}


def test_receive_is_idempotent_with_key(org_client, order):
    first, _ = _lines(order)
    client = org_client(Role.OPERATOR)
    body = {"items": [{"product": first.product_id, "quantity": "40"}]}

    one = _receive(client, order, body, HTTP_IDEMPOTENCY_KEY="delivery-1")
    two = _receive(client, order, body, HTTP_IDEMPOTENCY_KEY="delivery-1")

    assert one.status_code == two.status_code == 200
    assert _stock(order, first) == D("40")
    assert PurchaseReceipt.objects.count() == 1


def test_receive_is_atomic(org_client, order):
    """Required scenario 10: if the second line fails, the first line's stock is unchanged."""
    real_create = StockMovement.objects.create
    calls = {"n": 0}

    def fail_on_second(**kwargs):
        calls["n"] += 1
        if calls["n"] == 2:
            raise RuntimeError("database hiccup")
        return real_create(**kwargs)

    with mock.patch.object(StockMovement.objects, "create", side_effect=fail_on_second):
        with pytest.raises(RuntimeError):
            _receive(org_client(Role.OPERATOR), order)

    assert not InventoryBalance.objects.filter(quantity__gt=0).exists()
    assert not PurchaseReceipt.objects.exists()
    order.refresh_from_db()
    assert order.status == PurchaseStatus.APPROVED
    assert all(line.received_quantity == 0 for line in _lines(order))


def test_viewer_cannot_receive(org_client, order):
    assert _receive(org_client(Role.VIEWER), order).status_code == 403
