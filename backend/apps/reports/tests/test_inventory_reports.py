from datetime import timedelta
from decimal import Decimal

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.accounts.tests.factories import UserFactory
from apps.inventory.models import MovementType
from apps.inventory.services import decrease_stock, increase_stock
from apps.organizations.models import Role
from apps.products.tests.factories import ProductFactory
from apps.warehouses.tests.factories import WarehouseFactory

pytestmark = pytest.mark.django_db

VALUATION = "/api/v1/reports/inventory-valuation/"
MOVEMENTS = "/api/v1/reports/stock-movements/"
D = Decimal


def _change(organization, product, warehouse, quantity):
    function = increase_stock if quantity > 0 else decrease_stock
    function(
        organization=organization,
        product=product,
        warehouse=warehouse,
        quantity=abs(D(quantity)),
        movement_type=MovementType.ADJUSTMENT,
        user=UserFactory(),
    )


@pytest.fixture
def stock(organization):
    central = WarehouseFactory(organization=organization, name="Central")
    branch = WarehouseFactory(organization=organization, name="Branch")
    bearing = ProductFactory(organization=organization, sku="BRG", purchase_price=D("12.50"))
    motor = ProductFactory(organization=organization, sku="MTR", purchase_price=D("100.00"))
    _change(organization, bearing, central, 10)  # 125.00
    _change(organization, bearing, branch, 4)  # 50.00
    _change(organization, motor, central, 2)  # 200.00
    return {"central": central, "branch": branch, "bearing": bearing, "motor": motor}


def test_valuation_multiplies_quantity_by_purchase_price(org_client, stock):
    body = org_client(Role.VIEWER).get(VALUATION).json()

    items = {row["sku"]: row for row in body["items"]}
    assert items["BRG"]["quantity"] == "14.000"
    assert items["BRG"]["value"] == "175.00"
    assert items["MTR"]["value"] == "200.00"


def test_valuation_totals_per_warehouse_and_overall(org_client, stock):
    body = org_client(Role.VIEWER).get(VALUATION).json()

    per_warehouse = {row["name"]: row["value"] for row in body["warehouses"]}
    assert per_warehouse == {"Branch": "50.00", "Central": "325.00"}
    assert body["total_value"] == "375.00"


def test_valuation_filtered_by_warehouse(org_client, stock):
    body = org_client(Role.VIEWER).get(VALUATION, {"warehouse": stock["branch"].pk}).json()

    assert body["total_value"] == "50.00"
    assert [row["sku"] for row in body["items"]] == ["BRG"]


def test_movement_report_separates_in_and_out(org_client, organization, stock):
    _change(organization, stock["bearing"], stock["central"], -3)

    body = org_client(Role.VIEWER).get(MOVEMENTS).json()

    row = next(r for r in body["items"] if r["sku"] == "BRG")
    assert (row["total_in"], row["total_out"], row["net"]) == ("14.000", "3.000", "11.000")


def test_movement_report_respects_date_range(org_client, stock):
    today = timezone.localdate()
    client = org_client(Role.VIEWER)

    today_rows = client.get(MOVEMENTS, {"date_from": today, "date_to": today}).json()["items"]
    tomorrow = today + timedelta(days=1)
    future_rows = client.get(MOVEMENTS, {"date_from": tomorrow}).json()["items"]

    assert len(today_rows) == 2
    assert future_rows == []


def test_date_from_after_date_to_returns_400(org_client):
    response = org_client(Role.VIEWER).get(
        MOVEMENTS, {"date_from": "2026-02-01", "date_to": "2026-01-01"}
    )

    assert response.status_code == 400
    assert response.json()["error"]["details"]["date_to"][0]["code"] == "invalid_range"


def test_operator_cannot_view_reports(org_client):
    assert org_client(Role.OPERATOR).get(VALUATION).status_code == 403


def test_viewer_can_view_reports(org_client):
    assert org_client(Role.VIEWER).get(VALUATION).status_code == 200


def test_reports_isolated_per_organization(org_client, other_organization):
    product = ProductFactory(organization=other_organization, purchase_price=D("1"))
    _change(other_organization, product, WarehouseFactory(organization=other_organization), 5)

    assert org_client(Role.VIEWER).get(VALUATION).json()["total_value"] == "0.00"


def test_report_query_count_is_constant(org_client, organization, stock):
    client = org_client(Role.VIEWER)

    def count():
        with CaptureQueriesContext(connection) as ctx:
            client.get(VALUATION)
            client.get(MOVEMENTS)
        return len(ctx.captured_queries)

    before = count()
    for _ in range(5):
        _change(organization, ProductFactory(organization=organization), stock["central"], 1)

    assert count() == before
