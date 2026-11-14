import pytest
from django.db import IntegrityError

from apps.organizations.models import Role
from apps.products.models import Category
from apps.products.tests.factories import CategoryFactory, UnitFactory
from common.tests.crud import TenantCrudContract

CATEGORIES = "/api/v1/categories/"
UNITS = "/api/v1/units/"


class TestCategoryCrud(TenantCrudContract):
    url = CATEGORIES
    write_role = Role.MANAGER
    denied_write_role = Role.OPERATOR
    update_payload = {"name": "Renamed"}

    def make(self, organization):
        return CategoryFactory(organization=organization)

    def create_payload(self, organization):
        return {"name": "Bearings"}


class TestUnitCrud(TenantCrudContract):
    url = UNITS
    write_role = Role.MANAGER
    denied_write_role = Role.VIEWER
    soft_delete = False
    update_payload = {"symbol": "pcs"}

    def make(self, organization):
        return UnitFactory(organization=organization)

    def create_payload(self, organization):
        return {"name": "piece", "symbol": "pc"}


pytestmark = pytest.mark.django_db


def test_category_parent_from_other_organization_is_rejected(org_client, other_organization):
    foreign = CategoryFactory(organization=other_organization)

    response = org_client(Role.MANAGER).post(CATEGORIES, {"name": "Child", "parent": foreign.pk})

    assert response.status_code == 400
    assert response.json()["error"]["details"]["parent"][0]["code"] == "does_not_exist"


def test_category_cannot_be_its_own_parent(org_client, organization):
    category = CategoryFactory(organization=organization)

    response = org_client(Role.MANAGER).patch(
        f"{CATEGORIES}{category.pk}/", {"parent": category.pk}
    )

    assert response.status_code == 400
    assert response.json()["error"]["details"]["parent"][0]["code"] == "cycle"


def test_category_cannot_be_its_own_parent_in_database(organization):
    category = CategoryFactory(organization=organization)

    with pytest.raises(IntegrityError):
        Category.objects.filter(pk=category.pk).update(parent=category.pk)


def test_category_cycle_is_rejected(org_client, organization):
    root = CategoryFactory(organization=organization)
    child = CategoryFactory(organization=organization, parent=root)
    grandchild = CategoryFactory(organization=organization, parent=child)

    response = org_client(Role.MANAGER).patch(f"{CATEGORIES}{root.pk}/", {"parent": grandchild.pk})

    assert response.status_code == 400
    assert response.json()["error"]["details"]["parent"][0]["code"] == "cycle"


def test_duplicate_root_category_name_rejected(org_client, organization):
    CategoryFactory(organization=organization, name="Motors")

    response = org_client(Role.MANAGER).post(CATEGORIES, {"name": "motors"})

    assert response.status_code == 400
    assert response.json()["error"]["details"]["name"][0]["code"] == "unique"


def test_duplicate_root_category_name_rejected_by_database(organization):
    CategoryFactory(organization=organization, name="Motors")

    with pytest.raises(IntegrityError):
        CategoryFactory(organization=organization, name="Motors")


def test_same_name_allowed_under_different_parents(org_client, organization):
    first = CategoryFactory(organization=organization)
    second = CategoryFactory(organization=organization)
    client = org_client(Role.MANAGER)

    assert client.post(CATEGORIES, {"name": "Small", "parent": first.pk}).status_code == 201
    assert client.post(CATEGORIES, {"name": "Small", "parent": second.pk}).status_code == 201


def test_filter_root_categories(org_client, organization):
    root = CategoryFactory(organization=organization)
    CategoryFactory(organization=organization, parent=root)

    response = org_client(Role.VIEWER).get(CATEGORIES, {"parent__isnull": "true"})

    assert [c["id"] for c in response.json()["results"]] == [root.pk]


def test_unit_name_unique_per_organization(org_client, organization):
    UnitFactory(organization=organization, name="piece")

    response = org_client(Role.MANAGER).post(UNITS, {"name": "Piece", "symbol": "pc"})

    assert response.status_code == 400
    assert response.json()["error"]["details"]["name"][0]["code"] == "unique"


def test_delete_unused_unit_removes_it(org_client, organization):
    unit = UnitFactory(organization=organization)

    assert org_client(Role.MANAGER).delete(f"{UNITS}{unit.pk}/").status_code == 204
    assert not type(unit).objects.filter(pk=unit.pk).exists()
