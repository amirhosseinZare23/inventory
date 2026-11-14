import pytest

from apps.organizations.models import Role
from apps.products.tests.factories import ProductFactory
from apps.transfers.tests.factories import StockTransferFactory, StockTransferItemFactory

pytestmark = pytest.mark.django_db


def test_patch_draft_replaces_items_and_note(org_client, organization):
    transfer = StockTransferFactory(organization=organization)
    StockTransferItemFactory(transfer=transfer)
    other = ProductFactory(organization=organization)

    response = org_client(Role.OPERATOR).patch(
        f"/api/v1/transfers/{transfer.pk}/",
        {"note": "fragile", "items": [{"product": other.pk, "quantity": "4"}]},
        format="json",
    )

    assert response.status_code == 200
    body = response.json()
    assert body["note"] == "fragile"
    assert [(i["product"], i["quantity"]) for i in body["items"]] == [(other.pk, "4.000")]
