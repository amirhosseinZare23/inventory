from decimal import Decimal

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.inventory.models import InventoryBalance, StockMovement
from apps.organizations.models import Role
from apps.products.tests.factories import ProductFactory
from apps.purchases.models import PurchaseOrder, PurchaseStatus
from apps.purchases.tests.factories import PurchaseOrderFactory
from apps.suppliers.tests.factories import SupplierFactory
from apps.warehouses.tests.factories import WarehouseFactory

pytestmark = pytest.mark.django_db

URL = "/api/v1/purchases/"


@pytest.fixture
def refs(organization):
    return {
        "supplier": SupplierFactory(organization=organization),
        "warehouse": WarehouseFactory(organization=organization),
        "product": ProductFactory(organization=organization),
        "other_product": ProductFactory(organization=organization),
    }


def _body(refs, items=None, **extra):
    if items is None:
        items = [{"product": refs["product"].pk, "quantity": "100", "unit_price": "12.50"}]
    return {
        "supplier": refs["supplier"].pk,
        "warehouse": refs["warehouse"].pk,
        "items": items,
        **extra,
    }


def test_create_order_with_items_returns_draft_with_number(org_client, refs):
    response = org_client(Role.OPERATOR).post(URL, _body(refs), format="json")

    assert response.status_code == 201, response.content
    body = response.json()
    assert body["status"] == "DRAFT"
    assert body["number"] == "PO-000001"
    assert body["items"][0]["quantity"] == "100.000"
    assert body["items"][0]["outstanding_quantity"] == "100.000"
    assert body["supplier_detail"]["name"] == refs["supplier"].name


def test_create_does_not_change_stock(org_client, refs):
    """Required scenario 4 (part 1): creating an order must not increase stock."""
    org_client(Role.OPERATOR).post(URL, _body(refs), format="json")

    assert not InventoryBalance.objects.exists()
    assert not StockMovement.objects.exists()


def test_create_requires_at_least_one_item(org_client, refs):
    response = org_client(Role.OPERATOR).post(URL, _body(refs, items=[]), format="json")

    assert response.status_code == 400
    assert response.json()["error"]["details"]["items"][0]["code"] == "empty"


def test_duplicate_product_in_items_rejected(org_client, refs):
    line = {"product": refs["product"].pk, "quantity": "1", "unit_price": "1"}

    response = org_client(Role.OPERATOR).post(URL, _body(refs, items=[line, line]), format="json")

    assert response.status_code == 400
    assert response.json()["error"]["details"]["items"][0]["code"] == "duplicate_product"


def test_inactive_product_rejected(org_client, refs):
    refs["product"].is_active = False
    refs["product"].save()

    response = org_client(Role.OPERATOR).post(URL, _body(refs), format="json")

    assert response.status_code == 400
    assert response.json()["error"]["details"]["items"][0]["product"][0]["code"] == "inactive"


def test_supplier_from_other_organization_rejected(org_client, refs, other_organization):
    foreign = SupplierFactory(organization=other_organization)

    response = org_client(Role.OPERATOR).post(URL, _body(refs, supplier=foreign.pk), format="json")

    assert response.status_code == 400
    assert response.json()["error"]["details"]["supplier"][0]["code"] == "does_not_exist"


def test_product_from_other_organization_rejected(org_client, refs, other_organization):
    foreign = ProductFactory(organization=other_organization)
    line = {"product": foreign.pk, "quantity": "1", "unit_price": "1"}

    response = org_client(Role.OPERATOR).post(URL, _body(refs, items=[line]), format="json")

    assert response.status_code == 400
    item_error = response.json()["error"]["details"]["items"][0]["product"][0]
    assert item_error["code"] == "does_not_exist"


def test_patch_replaces_items_on_draft(org_client, refs):
    client = org_client(Role.OPERATOR)
    order = client.post(URL, _body(refs), format="json").json()
    new_items = [{"product": refs["other_product"].pk, "quantity": "5", "unit_price": "2.00"}]

    response = client.patch(
        f"{URL}{order['id']}/", {"items": new_items, "note": "x"}, format="json"
    )

    assert response.status_code == 200
    body = response.json()
    assert [i["product"] for i in body["items"]] == [refs["other_product"].pk]
    assert body["note"] == "x"


def test_patch_non_draft_returns_409(org_client, organization):
    order = PurchaseOrderFactory(organization=organization, status=PurchaseStatus.APPROVED)

    response = org_client(Role.OWNER).patch(f"{URL}{order.pk}/", {"note": "x"}, format="json")

    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "invalid_state"
    assert error["details"] == {"current": "APPROVED", "allowed": ["DRAFT"]}


def test_viewer_cannot_create(org_client, refs):
    assert org_client(Role.VIEWER).post(URL, _body(refs), format="json").status_code == 403


def test_viewer_can_read(org_client, organization):
    order = PurchaseOrderFactory(organization=organization)

    assert org_client(Role.VIEWER).get(f"{URL}{order.pk}/").status_code == 200


def test_other_organization_order_returns_404(org_client, other_organization):
    order = PurchaseOrderFactory(organization=other_organization)

    assert org_client(Role.OWNER).get(f"{URL}{order.pk}/").status_code == 404


def test_total_amount_is_sum_of_lines(org_client, refs):
    items = [
        {"product": refs["product"].pk, "quantity": "2", "unit_price": "10.00"},
        {"product": refs["other_product"].pk, "quantity": "1.5", "unit_price": "4.00"},
    ]

    body = org_client(Role.OPERATOR).post(URL, _body(refs, items=items), format="json").json()

    assert Decimal(body["total_amount"]) == Decimal("26.00")


def test_filter_by_status_and_search_by_number(org_client, organization):
    draft = PurchaseOrderFactory(organization=organization, number="PO-000777")
    PurchaseOrderFactory(organization=organization, status=PurchaseStatus.APPROVED)
    client = org_client(Role.VIEWER)

    by_status = client.get(URL, {"status": "DRAFT"}).json()["results"]
    by_number = client.get(URL, {"search": "777"}).json()["results"]

    assert [o["id"] for o in by_status] == [draft.pk]
    assert [o["id"] for o in by_number] == [draft.pk]


def test_list_query_count_is_constant(org_client, organization, refs):
    client = org_client(Role.VIEWER)

    def count():
        with CaptureQueriesContext(connection) as ctx:
            assert client.get(URL).status_code == 200
        return len(ctx.captured_queries)

    operator = org_client(Role.OPERATOR)
    operator.post(URL, _body(refs), format="json")
    few = count()
    for _ in range(5):
        operator.post(URL, _body(refs), format="json")

    assert count() == few
    assert PurchaseOrder.objects.count() == 6
