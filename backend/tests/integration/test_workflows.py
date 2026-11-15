"""Complete business stories through the HTTP API only, the way a frontend uses it."""

import pytest
from rest_framework.test import APIClient

from apps.organizations.models import Role
from apps.organizations.tests.factories import MembershipFactory

pytestmark = pytest.mark.django_db


class Api:
    """A tiny client that logs in for real and sends the organization header."""

    def __init__(self):
        self.client = APIClient()

    def call(self, method, path, data=None, expected=None):
        response = getattr(self.client, method)(f"/api/v1{path}", data, format="json")
        if expected is not None:
            assert response.status_code == expected, (method, path, response.content)
        return response.json() if response.content else None

    def login(self, email, password):
        tokens = self.call("post", "/auth/token/", {"email": email, "password": password}, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")

    def use(self, organization_id):
        self.client.credentials(
            HTTP_AUTHORIZATION=self.client._credentials["HTTP_AUTHORIZATION"],
            HTTP_X_ORGANIZATION_ID=str(organization_id),
        )


def _owner_with_catalog():
    api = Api()
    api.call(
        "post",
        "/auth/register/",
        {"email": "owner@example.com", "full_name": "Owner", "password": "Owner-Pass-2026"},
        201,
    )
    api.login("owner@example.com", "Owner-Pass-2026")
    organization = api.call("post", "/organizations/", {"name": "Acme Industries"}, 201)
    api.use(organization["id"])
    unit = api.call("post", "/units/", {"name": "piece", "symbol": "pc"}, 201)
    product = api.call(
        "post",
        "/products/",
        {
            "name": "Industrial Bearing",
            "sku": "BRG-001",
            "unit": unit["id"],
            "purchase_price": "12.50",
            "selling_price": "18.00",
            "minimum_stock": "20",
        },
        201,
    )
    central = api.call("post", "/warehouses/", {"name": "Central", "code": "WH-1"}, 201)
    branch = api.call("post", "/warehouses/", {"name": "Branch", "code": "WH-2"}, 201)
    return api, organization, product, central, branch


def _balance(api, product, warehouse):
    rows = api.call(
        "get", f"/inventory/?product={product['id']}&warehouse={warehouse['id']}", None, 200
    )
    return rows["results"][0]["quantity"] if rows["results"] else "0.000"


def test_full_purchase_to_sale_flow():
    api, _, product, central, _ = _owner_with_catalog()
    supplier = api.call("post", "/suppliers/", {"name": "Bearing Co"}, 201)
    customer = api.call("post", "/customers/", {"name": "Factory GmbH"}, 201)

    # Purchase: create -> submit -> approve -> receive in two deliveries.
    po = api.call(
        "post",
        "/purchases/",
        {
            "supplier": supplier["id"],
            "warehouse": central["id"],
            "items": [{"product": product["id"], "quantity": "100", "unit_price": "12.50"}],
        },
        201,
    )
    assert _balance(api, product, central) == "0.000"  # ordering does not change stock
    api.call("post", f"/purchases/{po['id']}/submit/", None, 200)
    api.call("post", f"/purchases/{po['id']}/approve/", None, 200)
    api.call(
        "post",
        f"/purchases/{po['id']}/receive/",
        {"items": [{"product": product["id"], "quantity": "60"}]},
        200,
    )
    po = api.call("post", f"/purchases/{po['id']}/receive/", {}, 200)
    assert po["status"] == "RECEIVED"
    assert _balance(api, product, central) == "100.000"

    # Sale: create -> confirm -> dispatch.
    so = api.call(
        "post",
        "/sales/",
        {
            "customer": customer["id"],
            "warehouse": central["id"],
            "items": [{"product": product["id"], "quantity": "85"}],
        },
        201,
    )
    api.call("post", f"/sales/{so['id']}/confirm/", None, 200)
    so = api.call("post", f"/sales/{so['id']}/dispatch/", None, 200)
    assert so["status"] == "DISPATCHED"
    assert _balance(api, product, central) == "15.000"

    # History, low stock and audit agree with what happened.
    movements = api.call("get", "/inventory/movements/", None, 200)["results"]
    assert [m["movement_type"] for m in movements] == [
        "SALE_DISPATCH",
        "PURCHASE_RECEIPT",
        "PURCHASE_RECEIPT",
    ]
    low = api.call("get", "/inventory/low-stock/", None, 200)["results"]
    assert [p["sku"] for p in low] == ["BRG-001"]
    actions = {log["action"] for log in api.call("get", "/audit-logs/", None, 200)["results"]}
    assert {"PURCHASE_APPROVED", "PURCHASE_RECEIVED", "SALE_DISPATCHED"} <= actions


def test_transfer_flow_between_two_warehouses():
    api, _, product, central, branch = _owner_with_catalog()
    api.call(
        "post",
        "/inventory/adjustments/",
        {
            "product": product["id"],
            "warehouse": central["id"],
            "quantity": "100",
            "reason": "INITIAL_STOCK",
        },
        201,
    )
    transfer = api.call(
        "post",
        "/transfers/",
        {
            "source": central["id"],
            "destination": branch["id"],
            "items": [{"product": product["id"], "quantity": "20"}],
        },
        201,
    )

    api.call("post", f"/transfers/{transfer['id']}/ship/", None, 200)
    assert (_balance(api, product, central), _balance(api, product, branch)) == ("80.000", "0.000")
    api.call("post", f"/transfers/{transfer['id']}/receive/", None, 200)
    assert (_balance(api, product, central), _balance(api, product, branch)) == ("80.000", "20.000")
    api.call("post", f"/transfers/{transfer['id']}/receive/", None, 409)  # not twice


# --- Tenant isolation ----------------------------------------------------------------

# (list path, detail path template or None, how to create a row of each kind)
TENANT_ENDPOINTS = [
    ("/warehouses/", "/warehouses/{id}/", "warehouse"),
    ("/categories/", "/categories/{id}/", "category"),
    ("/units/", "/units/{id}/", "unit"),
    ("/products/", "/products/{id}/", "product"),
    ("/suppliers/", "/suppliers/{id}/", "supplier"),
    ("/customers/", "/customers/{id}/", "customer"),
    ("/inventory/", "/inventory/{id}/", "balance"),
    ("/inventory/movements/", None, "movement"),
    ("/purchases/", "/purchases/{id}/", "purchase"),
    ("/sales/", "/sales/{id}/", "sale"),
    ("/transfers/", "/transfers/{id}/", "transfer"),
    ("/audit-logs/", "/audit-logs/{id}/", "audit"),
]


def _seed(organization):
    """One row of every kind in `organization`; returns {kind: id}."""
    from decimal import Decimal

    from apps.accounts.tests.factories import UserFactory
    from apps.audit.models import AuditLog
    from apps.customers.tests.factories import CustomerFactory
    from apps.inventory.services import adjust_stock
    from apps.products.tests.factories import CategoryFactory, ProductFactory
    from apps.purchases.tests.factories import PurchaseOrderFactory
    from apps.sales.tests.factories import SalesOrderFactory
    from apps.suppliers.tests.factories import SupplierFactory
    from apps.transfers.tests.factories import StockTransferFactory
    from apps.warehouses.tests.factories import WarehouseFactory

    product = ProductFactory(organization=organization)
    warehouse = WarehouseFactory(organization=organization)
    movement, _ = adjust_stock(
        organization=organization,
        user=UserFactory(),
        product=product,
        warehouse=warehouse,
        quantity=Decimal("5"),
        reason="INITIAL_STOCK",
    )
    return {
        "warehouse": warehouse.pk,
        "category": CategoryFactory(organization=organization).pk,
        "unit": product.unit_id,
        "product": product.pk,
        "supplier": SupplierFactory(organization=organization).pk,
        "customer": CustomerFactory(organization=organization).pk,
        "balance": product.balances.get().pk,
        "movement": movement.pk,
        "purchase": PurchaseOrderFactory(organization=organization).pk,
        "sale": SalesOrderFactory(organization=organization).pk,
        "transfer": StockTransferFactory(organization=organization).pk,
        "audit": AuditLog.objects.filter(organization=organization).first().pk,
    }


def test_two_organizations_are_fully_isolated(org_client, organization, other_organization):
    mine = _seed(organization)
    theirs = _seed(other_organization)
    client = org_client(Role.OWNER)

    for list_path, detail_path, kind in TENANT_ENDPOINTS:
        listed = client.get(f"/api/v1{list_path}").json()["results"]
        ids = {row["id"] for row in listed}
        assert mine[kind] in ids, list_path
        assert theirs[kind] not in ids, list_path
        if detail_path:
            response = client.get("/api/v1" + detail_path.format(id=theirs[kind]))
            assert response.status_code == 404, detail_path


# --- Role matrix ---------------------------------------------------------------------

OW, AD, MG, OP, VW = Role.OWNER, Role.ADMIN, Role.MANAGER, Role.OPERATOR, Role.VIEWER

# (method, path, roles that are allowed). Everyone else must get 403.
ROLE_MATRIX = [
    ("get", "/products/", {OW, AD, MG, OP, VW}),
    ("post", "/products/", {OW, AD, MG}),
    ("post", "/warehouses/", {OW, AD}),
    ("post", "/inventory/adjustments/", {OW, AD, MG}),
    ("post", "/purchases/", {OW, AD, MG, OP}),
    ("get", "/reports/inventory-valuation/", {OW, AD, MG, VW}),
    ("get", "/audit-logs/", {OW, AD}),
    ("get", "/notifications/", {OW, AD, MG, OP, VW}),
]


@pytest.mark.parametrize("role", [OW, AD, MG, OP, VW])
@pytest.mark.parametrize(("method", "path", "allowed"), ROLE_MATRIX)
def test_role_matrix(org_client, method, path, allowed, role):
    response = getattr(org_client(role), method)(f"/api/v1{path}", {}, format="json")

    if role in allowed:
        assert response.status_code != 403, (role, method, path)
    else:
        assert response.status_code == 403, (role, method, path, response.status_code)


def test_members_endpoint_is_admin_only(organization):
    for role, expected in [(OW, 200), (AD, 200), (MG, 403), (OP, 403), (VW, 403)]:
        member = MembershipFactory(organization=organization, role=role)
        client = APIClient()
        client.force_authenticate(member.user)
        assert (
            client.get(f"/api/v1/organizations/{organization.pk}/members/").status_code == expected
        )
