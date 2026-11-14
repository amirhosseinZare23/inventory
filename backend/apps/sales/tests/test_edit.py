from decimal import Decimal

import pytest

from apps.organizations.models import Role
from apps.products.tests.factories import ProductFactory
from apps.sales.tests.factories import SalesOrderFactory, SalesOrderItemFactory

pytestmark = pytest.mark.django_db


def test_patch_draft_replaces_items_and_note(org_client, organization):
    order = SalesOrderFactory(organization=organization)
    SalesOrderItemFactory(order=order)
    other = ProductFactory(organization=organization, selling_price=Decimal("7.00"))

    response = org_client(Role.OPERATOR).patch(
        f"/api/v1/sales/{order.pk}/",
        {"note": "call first", "items": [{"product": other.pk, "quantity": "3"}]},
        format="json",
    )

    assert response.status_code == 200
    body = response.json()
    assert body["note"] == "call first"
    assert [(i["product"], i["unit_price"]) for i in body["items"]] == [(other.pk, "7.00")]
