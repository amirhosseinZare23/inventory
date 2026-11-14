from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.accounts.tests.factories import UserFactory
from apps.inventory.models import MovementType
from apps.inventory.services import increase_stock
from apps.organizations.models import Role
from apps.products.tests.factories import ProductFactory
from apps.purchases.models import PurchaseStatus
from apps.purchases.services import receive_order
from apps.purchases.tests.factories import PurchaseOrderFactory, PurchaseOrderItemFactory
from apps.sales.models import SalesStatus
from apps.sales.services import dispatch_order
from apps.sales.tests.factories import SalesOrderFactory, SalesOrderItemFactory
from apps.suppliers.tests.factories import SupplierFactory
from apps.warehouses.tests.factories import WarehouseFactory

pytestmark = pytest.mark.django_db

PURCHASES = "/api/v1/reports/purchases/"
SALES = "/api/v1/reports/sales/"
D = Decimal


@pytest.fixture
def warehouse(organization):
    return WarehouseFactory(organization=organization)


def _po(
    organization, warehouse, supplier, product, quantity, price, status=PurchaseStatus.APPROVED
):
    order = PurchaseOrderFactory(
        organization=organization, warehouse=warehouse, supplier=supplier, status=status
    )
    PurchaseOrderItemFactory(
        order=order, product=product, quantity=D(quantity), unit_price=D(price)
    )
    return order


def test_purchase_report_counts_only_received_quantities(org_client, organization, warehouse):
    supplier = SupplierFactory(organization=organization, name="Acme")
    product = ProductFactory(organization=organization, sku="BRG")
    received = _po(organization, warehouse, supplier, product, "100", "2.00")
    _po(organization, warehouse, supplier, product, "500", "2.00")  # approved, nothing received
    receive_order(
        order=received, user=UserFactory(), items=[{"product": product, "quantity": D("40")}]
    )

    body = org_client(Role.VIEWER).get(PURCHASES).json()

    assert body["suppliers"] == [
        {"supplier": supplier.pk, "name": "Acme", "orders": 1, "value": "80.00"}
    ]
    assert body["top_products"][0]["quantity"] == "40.000"


def test_sales_report_counts_only_dispatched_orders(org_client, organization, warehouse):
    product = ProductFactory(organization=organization, sku="BRG")
    increase_stock(
        organization=organization,
        product=product,
        warehouse=warehouse,
        quantity=D("100"),
        movement_type=MovementType.ADJUSTMENT,
        user=UserFactory(),
    )
    dispatched = SalesOrderFactory(
        organization=organization, warehouse=warehouse, status=SalesStatus.CONFIRMED
    )
    SalesOrderItemFactory(
        order=dispatched, product=product, quantity=D("10"), unit_price=D("18.00")
    )
    dispatch_order(order=dispatched, user=UserFactory())
    draft = SalesOrderFactory(organization=organization, warehouse=warehouse)
    SalesOrderItemFactory(order=draft, product=product, quantity=D("99"))

    body = org_client(Role.VIEWER).get(SALES).json()

    assert body["customers"] == [
        {
            "customer": dispatched.customer_id,
            "name": dispatched.customer.name,
            "orders": 1,
            "value": "180.00",
        }
    ]
    assert body["top_products"] == [
        {"product": product.pk, "sku": "BRG", "name": product.name, "quantity": "10.000"}
    ]


def test_top_products_are_ordered_and_limited(org_client, organization, warehouse):
    supplier = SupplierFactory(organization=organization)
    for index in range(12):
        product = ProductFactory(organization=organization, sku=f"P{index:02d}")
        order = _po(organization, warehouse, supplier, product, str(index + 1), "1")
        receive_order(order=order, user=UserFactory())

    top = org_client(Role.VIEWER).get(PURCHASES).json()["top_products"]

    assert len(top) == 10
    assert [row["sku"] for row in top[:3]] == ["P11", "P10", "P09"]


def test_reports_respect_date_range(org_client, organization, warehouse):
    supplier = SupplierFactory(organization=organization)
    product = ProductFactory(organization=organization)
    receive_order(
        order=_po(organization, warehouse, supplier, product, "5", "1"), user=UserFactory()
    )
    tomorrow = (timezone.localdate() + timedelta(days=1)).isoformat()

    body = org_client(Role.VIEWER).get(PURCHASES, {"date_from": tomorrow}).json()

    assert body["suppliers"] == [] and body["top_products"] == []


def test_reports_isolated_per_organization(org_client, other_organization):
    warehouse = WarehouseFactory(organization=other_organization)
    product = ProductFactory(organization=other_organization)
    order = _po(
        other_organization,
        warehouse,
        SupplierFactory(organization=other_organization),
        product,
        "5",
        "1",
    )
    receive_order(order=order, user=UserFactory())

    body = org_client(Role.VIEWER).get(PURCHASES).json()

    assert body["suppliers"] == []


def test_operator_cannot_view_business_reports(org_client):
    client = org_client(Role.OPERATOR)

    assert client.get(PURCHASES).status_code == 403
    assert client.get(SALES).status_code == 403
