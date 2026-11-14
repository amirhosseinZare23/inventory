import pytest
from django.db import IntegrityError

from apps.accounts.tests.factories import UserFactory
from apps.organizations.models import Role
from apps.warehouses.models import Warehouse
from apps.warehouses.tests.factories import WarehouseFactory
from common.tests.crud import TenantCrudContract

URL = "/api/v1/warehouses/"


class TestWarehouseCrud(TenantCrudContract):
    url = URL
    write_role = Role.ADMIN
    denied_write_role = Role.MANAGER
    update_payload = {"name": "Renamed"}

    def make(self, organization):
        return WarehouseFactory(organization=organization)

    def create_payload(self, organization):
        return {"name": "Central Warehouse", "code": "wh-main", "address": "Berlin"}


pytestmark = pytest.mark.django_db


def test_code_is_stored_upper_case(org_client):
    response = org_client(Role.ADMIN).post(URL, {"name": "A", "code": " wh-001 "})

    assert response.json()["code"] == "WH-001"


def test_code_unique_per_organization(org_client, organization):
    WarehouseFactory(organization=organization, code="WH-001")

    response = org_client(Role.ADMIN).post(URL, {"name": "B", "code": "wh-001"})

    assert response.status_code == 400
    assert response.json()["error"]["details"]["code"][0]["code"] == "unique"


def test_code_unique_in_database(organization):
    WarehouseFactory(organization=organization, code="WH-001")

    with pytest.raises(IntegrityError):
        Warehouse.objects.create(organization=organization, name="Dup", code="WH-001")


def test_same_code_allowed_in_different_organizations(org_client, other_organization):
    WarehouseFactory(organization=other_organization, code="WH-001")

    response = org_client(Role.ADMIN).post(URL, {"name": "A", "code": "WH-001"})

    assert response.status_code == 201


def test_update_keeps_own_code(org_client, organization):
    warehouse = WarehouseFactory(organization=organization, code="WH-001")

    response = org_client(Role.ADMIN).patch(f"{URL}{warehouse.pk}/", {"code": "WH-001"})

    assert response.status_code == 200


def test_manager_must_be_member_of_organization(org_client, membership_factory, organization):
    stranger = UserFactory()
    member = membership_factory(organization=organization, role=Role.OPERATOR).user
    client = org_client(Role.ADMIN)

    rejected = client.post(URL, {"name": "A", "code": "A", "manager": stranger.pk})
    accepted = client.post(URL, {"name": "B", "code": "B", "manager": member.pk})

    assert rejected.status_code == 400
    assert rejected.json()["error"]["details"]["manager"][0]["code"] == "not_a_member"
    assert accepted.status_code == 201


def test_manager_role_cannot_create_warehouse(org_client):
    response = org_client(Role.MANAGER).post(URL, {"name": "A", "code": "A"})

    assert response.status_code == 403


def test_filter_and_search(org_client, organization):
    WarehouseFactory(organization=organization, name="Central", code="C-1")
    WarehouseFactory(organization=organization, name="Production", code="P-1", is_active=False)
    client = org_client(Role.VIEWER)

    active = client.get(URL, {"is_active": "true"}).json()["results"]
    found = client.get(URL, {"search": "prod"}).json()["results"]

    assert [w["code"] for w in active] == ["C-1"]
    assert [w["code"] for w in found] == ["P-1"]
