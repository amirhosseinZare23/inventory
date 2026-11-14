from decimal import Decimal

import pytest

from apps.accounts.tests.factories import UserFactory
from apps.inventory.models import MovementType
from apps.inventory.services import increase_stock
from apps.organizations.models import Role
from apps.products.tests.factories import ProductFactory
from apps.warehouses.tests.factories import WarehouseFactory

pytestmark = pytest.mark.django_db

SUMMARY = "/api/v1/inventory/summary/"
LOW = "/api/v1/inventory/low-stock/"


def _stock(organization, product, warehouse, quantity):
    increase_stock(
        organization=organization,
        product=product,
        warehouse=warehouse,
        quantity=Decimal(quantity),
        movement_type=MovementType.ADJUSTMENT,
        user=UserFactory(),
    )


def _by_sku(response):
    return {row["sku"]: row for row in response.json()["results"]}


def test_summary_sums_across_warehouses(org_client, organization):
    product = ProductFactory(organization=organization, sku="BRG")
    _stock(organization, product, WarehouseFactory(organization=organization), "100")
    _stock(organization, product, WarehouseFactory(organization=organization), "50.5")

    rows = _by_sku(org_client(Role.VIEWER).get(SUMMARY))

    assert rows["BRG"]["total_quantity"] == "150.500"


def test_summary_includes_products_without_stock(org_client, organization):
    ProductFactory(organization=organization, sku="EMPTY")

    rows = _by_sku(org_client(Role.VIEWER).get(SUMMARY))

    assert rows["EMPTY"]["total_quantity"] == "0.000"


def test_low_stock_lists_products_below_minimum(org_client, organization):
    warehouse = WarehouseFactory(organization=organization)
    low = ProductFactory(organization=organization, sku="LOW", minimum_stock=Decimal("20"))
    ok = ProductFactory(organization=organization, sku="OK", minimum_stock=Decimal("20"))
    ProductFactory(organization=organization, sku="NONE", minimum_stock=Decimal("5"))
    _stock(organization, low, warehouse, "19")
    _stock(organization, ok, warehouse, "20")

    rows = _by_sku(org_client(Role.VIEWER).get(LOW))

    assert set(rows) == {"LOW", "NONE"}


def test_low_stock_compares_total_not_per_warehouse(org_client, organization):
    product = ProductFactory(organization=organization, sku="SPLIT", minimum_stock=Decimal("20"))
    _stock(organization, product, WarehouseFactory(organization=organization), "15")
    _stock(organization, product, WarehouseFactory(organization=organization), "15")

    assert "SPLIT" not in _by_sku(org_client(Role.VIEWER).get(LOW))


def test_low_stock_excludes_inactive_products(org_client, organization):
    ProductFactory(
        organization=organization, sku="OLD", minimum_stock=Decimal("5"), is_active=False
    )

    assert "OLD" not in _by_sku(org_client(Role.VIEWER).get(LOW))


def test_low_stock_excludes_products_with_zero_minimum(org_client, organization):
    ProductFactory(organization=organization, sku="ZERO", minimum_stock=Decimal("0"))

    assert "ZERO" not in _by_sku(org_client(Role.VIEWER).get(LOW))


def test_summary_only_for_current_organization(org_client, other_organization):
    ProductFactory(organization=other_organization, sku="FOREIGN")

    assert "FOREIGN" not in _by_sku(org_client(Role.VIEWER).get(SUMMARY))
