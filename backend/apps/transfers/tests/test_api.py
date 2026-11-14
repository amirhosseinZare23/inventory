import pytest

from apps.inventory.models import StockMovement
from apps.organizations.models import Role
from apps.products.tests.factories import ProductFactory
from apps.transfers.models import TransferStatus
from apps.transfers.tests.factories import StockTransferFactory
from apps.warehouses.tests.factories import WarehouseFactory

pytestmark = pytest.mark.django_db

URL = "/api/v1/transfers/"


@pytest.fixture
def refs(organization):
    return {
        "source": WarehouseFactory(organization=organization),
        "destination": WarehouseFactory(organization=organization),
        "product": ProductFactory(organization=organization),
    }


def _body(refs, **extra):
    return {
        "source": refs["source"].pk,
        "destination": refs["destination"].pk,
        "items": [{"product": refs["product"].pk, "quantity": "20"}],
        **extra,
    }


def test_create_transfer_returns_draft(org_client, refs):
    response = org_client(Role.OPERATOR).post(URL, _body(refs), format="json")

    assert response.status_code == 201, response.content
    body = response.json()
    assert body["status"] == "DRAFT"
    assert body["number"] == "TR-000001"
    assert body["source_detail"]["code"] == refs["source"].code


def test_same_source_and_destination_rejected(org_client, refs):
    """Required scenario 6 (API level)."""
    response = org_client(Role.OPERATOR).post(
        URL, _body(refs, destination=refs["source"].pk), format="json"
    )

    assert response.status_code == 400
    assert response.json()["error"]["details"]["destination"][0]["code"] == "same_warehouse"


def test_patch_destination_equal_to_stored_source_rejected(org_client, organization, refs):
    transfer = StockTransferFactory(organization=organization, source=refs["source"])

    response = org_client(Role.OPERATOR).patch(
        f"{URL}{transfer.pk}/", {"destination": refs["source"].pk}, format="json"
    )

    assert response.status_code == 400
    assert response.json()["error"]["details"]["destination"][0]["code"] == "same_warehouse"


def test_warehouse_from_other_organization_rejected(org_client, refs, other_organization):
    foreign = WarehouseFactory(organization=other_organization)

    response = org_client(Role.OPERATOR).post(
        URL, _body(refs, destination=foreign.pk), format="json"
    )

    assert response.status_code == 400
    assert response.json()["error"]["details"]["destination"][0]["code"] == "does_not_exist"


def test_create_does_not_change_stock(org_client, refs):
    org_client(Role.OPERATOR).post(URL, _body(refs), format="json")

    assert not StockMovement.objects.exists()


def test_patch_non_draft_returns_409(org_client, organization):
    transfer = StockTransferFactory(organization=organization, status=TransferStatus.IN_TRANSIT)

    response = org_client(Role.OWNER).patch(f"{URL}{transfer.pk}/", {"note": "x"}, format="json")

    assert response.status_code == 409


def test_viewer_cannot_create(org_client, refs):
    assert org_client(Role.VIEWER).post(URL, _body(refs), format="json").status_code == 403
