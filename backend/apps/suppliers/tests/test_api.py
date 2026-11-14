import pytest

from apps.organizations.models import Role
from apps.suppliers.tests.factories import SupplierFactory
from common.tests.crud import TenantCrudContract

URL = "/api/v1/suppliers/"


class TestSupplierCrud(TenantCrudContract):
    url = URL
    write_role = Role.MANAGER
    denied_write_role = Role.OPERATOR
    update_payload = {"phone": "+49 30 1234567"}

    def make(self, organization):
        return SupplierFactory(organization=organization)

    def create_payload(self, organization):
        return {"name": "Acme Parts", "email": "sales@acme.example", "phone": "+49 30 5550001"}


pytestmark = pytest.mark.django_db


def test_name_unique_within_organization(org_client, organization):
    SupplierFactory(organization=organization, name="Acme Parts")

    response = org_client(Role.MANAGER).post(URL, {"name": "acme parts"})

    assert response.status_code == 400
    assert response.json()["error"]["details"]["name"][0]["code"] == "unique"


def test_same_name_allowed_in_other_organization(org_client, other_organization):
    SupplierFactory(organization=other_organization, name="Acme Parts")

    assert org_client(Role.MANAGER).post(URL, {"name": "Acme Parts"}).status_code == 201


def test_search_by_phone(org_client, organization):
    target = SupplierFactory(organization=organization, phone="+98 21 8888 1234")
    SupplierFactory(organization=organization, phone="+49 30 0000000")

    response = org_client(Role.VIEWER).get(URL, {"search": "8888"})

    assert [row["id"] for row in response.json()["results"]] == [target.pk]


def test_invalid_email_rejected(org_client):
    response = org_client(Role.MANAGER).post(URL, {"name": "X", "email": "not-an-email"})

    assert response.status_code == 400
    assert response.json()["error"]["details"]["email"][0]["code"] == "invalid"
