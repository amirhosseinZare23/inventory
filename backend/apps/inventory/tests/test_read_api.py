from datetime import timedelta
from decimal import Decimal

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.accounts.tests.factories import UserFactory
from apps.inventory.models import MovementType, StockMovement
from apps.inventory.services import increase_stock
from apps.organizations.models import Role
from apps.products.tests.factories import ProductFactory
from apps.warehouses.tests.factories import WarehouseFactory

pytestmark = pytest.mark.django_db

BALANCES = "/api/v1/inventory/"
MOVEMENTS = "/api/v1/inventory/movements/"


def _stock(organization, product, warehouse, quantity):
    return increase_stock(
        organization=organization,
        product=product,
        warehouse=warehouse,
        quantity=Decimal(quantity),
        movement_type=MovementType.ADJUSTMENT,
        user=UserFactory(),
    )


@pytest.fixture
def two_warehouses(organization):
    product = ProductFactory(organization=organization)
    central = WarehouseFactory(organization=organization)
    production = WarehouseFactory(organization=organization)
    _stock(organization, product, central, "100")
    _stock(organization, product, production, "50")
    return product, central, production


def _ids(response):
    return [row["id"] for row in response.json()["results"]]


def test_balances_filtered_by_warehouse(org_client, two_warehouses):
    product, central, _ = two_warehouses

    response = org_client(Role.VIEWER).get(BALANCES, {"warehouse": central.pk})

    rows = response.json()["results"]
    assert len(rows) == 1
    assert rows[0]["quantity"] == "100.000"
    assert rows[0]["product_detail"]["sku"] == product.sku


def test_balances_only_for_current_organization(org_client, two_warehouses, other_organization):
    product = ProductFactory(organization=other_organization)
    _stock(other_organization, product, WarehouseFactory(organization=other_organization), "7")

    response = org_client(Role.VIEWER).get(BALANCES)

    assert response.json()["count"] == 2


def test_balance_detail_and_in_stock_filter(org_client, organization, two_warehouses):
    empty_product = ProductFactory(organization=organization)
    warehouse = two_warehouses[1]
    _stock(organization, empty_product, warehouse, "1")
    from apps.inventory.services import decrease_stock

    decrease_stock(
        organization=organization,
        product=empty_product,
        warehouse=warehouse,
        quantity=Decimal("1"),
        movement_type=MovementType.ADJUSTMENT,
        user=UserFactory(),
    )
    client = org_client(Role.VIEWER)

    assert client.get(BALANCES, {"in_stock": "true"}).json()["count"] == 2
    empty = client.get(BALANCES, {"in_stock": "false"}).json()["results"]
    assert [row["quantity"] for row in empty] == ["0.000"]
    assert client.get(f"{BALANCES}{empty[0]['id']}/").status_code == 200


def test_movements_filtered_by_product_and_date_range(org_client, organization, two_warehouses):
    product, central, _ = two_warehouses
    other = ProductFactory(organization=organization)
    _stock(organization, other, central, "3")
    client = org_client(Role.VIEWER)
    today = timezone.localdate()

    by_product = client.get(MOVEMENTS, {"product": product.pk}).json()
    in_range = client.get(MOVEMENTS, {"created_after": today.isoformat()}).json()
    future = client.get(
        MOVEMENTS, {"created_after": (today + timedelta(days=1)).isoformat()}
    ).json()

    assert by_product["count"] == 2
    assert in_range["count"] == 3
    assert future["count"] == 0


def test_movements_newest_first(org_client, organization, two_warehouses):
    response = org_client(Role.VIEWER).get(MOVEMENTS)

    ids = _ids(response)
    assert ids == sorted(ids, reverse=True)


def test_movements_are_read_only(org_client, two_warehouses):
    client = org_client(Role.OWNER)
    movement = StockMovement.objects.first()

    assert client.post(MOVEMENTS, {}).status_code == 405
    assert client.patch(f"{MOVEMENTS}{movement.pk}/", {}).status_code in (404, 405)
    assert client.delete(f"{MOVEMENTS}{movement.pk}/").status_code in (404, 405)
    assert client.post(BALANCES, {}).status_code == 405


def test_movement_list_query_count_is_constant(org_client, organization):
    client = org_client(Role.VIEWER)
    warehouse = WarehouseFactory(organization=organization)

    def count():
        with CaptureQueriesContext(connection) as ctx:
            assert client.get(MOVEMENTS).status_code == 200
        return len(ctx.captured_queries)

    _stock(organization, ProductFactory(organization=organization), warehouse, "1")
    few = count()
    for _ in range(10):
        _stock(organization, ProductFactory(organization=organization), warehouse, "1")

    assert count() == few
