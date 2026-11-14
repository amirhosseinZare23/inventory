from decimal import Decimal

import pytest

from apps.customers.tests.factories import CustomerFactory
from apps.inventory.models import StockMovement
from apps.organizations.models import Role
from apps.products.tests.factories import ProductFactory
from apps.sales.models import SalesStatus
from apps.sales.tests.factories import SalesOrderFactory
from apps.warehouses.tests.factories import WarehouseFactory

pytestmark = pytest.mark.django_db

URL = "/api/v1/sales/"


@pytest.fixture
def refs(organization):
    return {
        "customer": CustomerFactory(organization=organization),
        "warehouse": WarehouseFactory(organization=organization),
        "product": ProductFactory(organization=organization, selling_price=Decimal("18.00")),
    }


def _body(refs, items=None, **extra):
    if items is None:
        items = [{"product": refs["product"].pk, "quantity": "10"}]
    return {
        "customer": refs["customer"].pk,
        "warehouse": refs["warehouse"].pk,
        "items": items,
        **extra,
    }


def test_create_order_returns_draft_with_number(org_client, refs):
    response = org_client(Role.OPERATOR).post(URL, _body(refs), format="json")

    assert response.status_code == 201, response.content
    body = response.json()
    assert body["status"] == "DRAFT"
    assert body["number"] == "SO-000001"
    assert Decimal(body["total_amount"]) == Decimal("180")


def test_unit_price_defaults_to_selling_price(org_client, refs):
    body = org_client(Role.OPERATOR).post(URL, _body(refs), format="json").json()

    assert body["items"][0]["unit_price"] == "18.00"


def test_explicit_unit_price_is_kept(org_client, refs):
    items = [{"product": refs["product"].pk, "quantity": "1", "unit_price": "15.00"}]

    body = org_client(Role.OPERATOR).post(URL, _body(refs, items=items), format="json").json()

    assert body["items"][0]["unit_price"] == "15.00"


def test_price_change_does_not_affect_existing_order(org_client, refs):
    client = org_client(Role.OPERATOR)
    order = client.post(URL, _body(refs), format="json").json()
    refs["product"].selling_price = Decimal("99.00")
    refs["product"].save()

    body = client.get(f"{URL}{order['id']}/").json()

    assert body["items"][0]["unit_price"] == "18.00"


def test_inactive_product_rejected(org_client, refs):
    refs["product"].is_active = False
    refs["product"].save()

    response = org_client(Role.OPERATOR).post(URL, _body(refs), format="json")

    assert response.status_code == 400


def test_customer_from_other_organization_rejected(org_client, refs, other_organization):
    foreign = CustomerFactory(organization=other_organization)

    response = org_client(Role.OPERATOR).post(URL, _body(refs, customer=foreign.pk), format="json")

    assert response.status_code == 400
    assert response.json()["error"]["details"]["customer"][0]["code"] == "does_not_exist"


def test_create_does_not_change_stock(org_client, refs):
    org_client(Role.OPERATOR).post(URL, _body(refs), format="json")

    assert not StockMovement.objects.exists()


def test_patch_non_draft_returns_409(org_client, organization):
    order = SalesOrderFactory(organization=organization, status=SalesStatus.CONFIRMED)

    response = org_client(Role.OWNER).patch(f"{URL}{order.pk}/", {"note": "x"}, format="json")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "invalid_state"


def test_viewer_cannot_create(org_client, refs):
    assert org_client(Role.VIEWER).post(URL, _body(refs), format="json").status_code == 403


def test_other_organization_order_returns_404(org_client, other_organization):
    order = SalesOrderFactory(organization=other_organization)

    assert org_client(Role.OWNER).get(f"{URL}{order.pk}/").status_code == 404
