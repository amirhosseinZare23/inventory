from decimal import Decimal

import pytest

from apps.inventory.models import InventoryBalance, StockMovement
from apps.organizations.models import Role
from apps.products.tests.factories import ProductFactory
from apps.warehouses.tests.factories import WarehouseFactory

pytestmark = pytest.mark.django_db

URL = "/api/v1/inventory/adjustments/"


@pytest.fixture
def stock(organization):
    return {
        "product": ProductFactory(organization=organization),
        "warehouse": WarehouseFactory(organization=organization),
    }


def _body(stock, quantity, reason="COUNT_CORRECTION", **extra):
    return {
        "product": stock["product"].pk,
        "warehouse": stock["warehouse"].pk,
        "quantity": quantity,
        "reason": reason,
        **extra,
    }


def _balance(stock):
    return InventoryBalance.objects.get(product=stock["product"], warehouse=stock["warehouse"])


def test_manager_can_increase_stock(org_client, stock):
    response = org_client(Role.MANAGER).post(
        URL, _body(stock, "100", "INITIAL_STOCK"), format="json"
    )

    assert response.status_code == 201, response.content
    body = response.json()
    assert body["movement_type"] == "INITIAL"
    assert body["quantity"] == "100.000"
    assert body["balance_after"] == "100.000"
    assert _balance(stock).quantity == Decimal("100")


def test_decrease_below_zero_returns_409_with_details(org_client, stock):
    client = org_client(Role.MANAGER)
    client.post(URL, _body(stock, "4", "INITIAL_STOCK"), format="json")

    response = client.post(URL, _body(stock, "-10", "DAMAGE"), format="json")

    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "insufficient_stock"
    assert error["details"]["available"] == "4.000"
    assert error["details"]["requested"] == "10.000"


def test_operator_cannot_adjust(org_client, stock):
    response = org_client(Role.OPERATOR).post(URL, _body(stock, "5"), format="json")

    assert response.status_code == 403


def test_same_idempotency_key_applies_once(org_client, stock):
    client = org_client(Role.MANAGER)
    headers = {"HTTP_IDEMPOTENCY_KEY": "4b5c1f0e-retry-test"}

    first = client.post(URL, _body(stock, "10"), format="json", **headers)
    second = client.post(URL, _body(stock, "10"), format="json", **headers)

    assert first.status_code == 201
    assert second.status_code == 200
    assert second.json()["id"] == first.json()["id"]
    assert _balance(stock).quantity == Decimal("10")
    assert StockMovement.objects.count() == 1


def test_different_keys_apply_twice(org_client, stock):
    client = org_client(Role.MANAGER)

    client.post(URL, _body(stock, "10"), format="json", HTTP_IDEMPOTENCY_KEY="a")
    client.post(URL, _body(stock, "10"), format="json", HTTP_IDEMPOTENCY_KEY="b")

    assert _balance(stock).quantity == Decimal("20")


def test_idempotency_keys_are_scoped_per_organization(org_client, stock, other_organization):
    other_stock = {
        "product": ProductFactory(organization=other_organization),
        "warehouse": WarehouseFactory(organization=other_organization),
    }
    key = {"HTTP_IDEMPOTENCY_KEY": "shared-key"}

    mine = org_client(Role.MANAGER).post(URL, _body(stock, "1"), format="json", **key)
    theirs = org_client(Role.MANAGER, org=other_organization).post(
        URL, _body(other_stock, "1"), format="json", **key
    )

    assert mine.status_code == theirs.status_code == 201


def test_initial_stock_only_once_per_product_and_warehouse(org_client, stock):
    client = org_client(Role.MANAGER)
    client.post(URL, _body(stock, "5", "INITIAL_STOCK"), format="json")

    response = client.post(URL, _body(stock, "5", "INITIAL_STOCK"), format="json")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "initial_stock_exists"


def test_product_from_other_organization_rejected(org_client, stock, other_organization):
    foreign = ProductFactory(organization=other_organization)

    response = org_client(Role.MANAGER).post(
        URL, {**_body(stock, "5"), "product": foreign.pk}, format="json"
    )

    assert response.status_code == 400
    assert response.json()["error"]["details"]["product"][0]["code"] == "does_not_exist"


def test_adjustment_requires_reason(org_client, stock):
    body = _body(stock, "5")
    del body["reason"]

    response = org_client(Role.MANAGER).post(URL, body, format="json")

    assert response.status_code == 400
    assert response.json()["error"]["details"]["reason"][0]["code"] == "required"


def test_zero_quantity_rejected(org_client, stock):
    response = org_client(Role.MANAGER).post(URL, _body(stock, "0"), format="json")

    assert response.status_code == 400
    assert response.json()["error"]["details"]["quantity"][0]["code"] == "zero"


def test_inactive_warehouse_rejected(org_client, stock):
    stock["warehouse"].is_active = False
    stock["warehouse"].save()

    response = org_client(Role.MANAGER).post(URL, _body(stock, "5"), format="json")

    assert response.status_code == 400
    assert response.json()["error"]["details"]["warehouse"][0]["code"] == "inactive"
