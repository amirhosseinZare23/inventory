from decimal import Decimal

import pytest
from django.db import IntegrityError

from apps.organizations.models import Role
from apps.products.models import Product
from apps.products.tests.factories import CategoryFactory, ProductFactory, UnitFactory
from common.tests.crud import TenantCrudContract

URL = "/api/v1/products/"


class TestProductCrud(TenantCrudContract):
    url = URL
    write_role = Role.MANAGER
    denied_write_role = Role.OPERATOR
    update_payload = {"name": "Renamed"}

    def make(self, organization):
        return ProductFactory(organization=organization)

    def create_payload(self, organization):
        unit = UnitFactory(organization=organization)
        return {"name": "Industrial Bearing", "sku": "brg-001", "unit": unit.pk}


pytestmark = pytest.mark.django_db


def _payload(organization, **overrides):
    unit = UnitFactory(organization=organization)
    return {
        "name": "Industrial Bearing",
        "sku": "BRG-001",
        "barcode": "123456789",
        "unit": unit.pk,
        "purchase_price": "12.50",
        "selling_price": "18.00",
        "minimum_stock": "20.000",
        **overrides,
    }


def test_create_returns_nested_details_and_decimal_strings(org_client, organization):
    category = CategoryFactory(organization=organization)

    response = org_client(Role.MANAGER).post(
        URL, _payload(organization, category=category.pk), format="json"
    )

    assert response.status_code == 201, response.content
    body = response.json()
    assert body["category_detail"] == {"id": category.pk, "name": category.name}
    assert body["unit_detail"]["symbol"]
    assert body["purchase_price"] == "12.50"
    assert body["minimum_stock"] == "20.000"


def test_user_cannot_access_other_organization_product(org_client, other_organization):
    """Required scenario 1: changing the ID in the URL must not reveal another tenant's data."""
    foreign = ProductFactory(organization=other_organization)

    response = org_client(Role.OWNER).get(f"{URL}{foreign.pk}/")

    assert response.status_code == 404


def test_sku_unique_within_organization(org_client, organization):
    """Required scenario 3."""
    ProductFactory(organization=organization, sku="BRG-001")

    response = org_client(Role.MANAGER).post(
        URL, _payload(organization, sku=" brg-001 "), format="json"
    )

    assert response.status_code == 400
    assert response.json()["error"]["details"]["sku"][0]["code"] == "unique"


def test_same_sku_allowed_in_other_organization(org_client, organization, other_organization):
    ProductFactory(organization=other_organization, sku="BRG-001")

    response = org_client(Role.MANAGER).post(URL, _payload(organization), format="json")

    assert response.status_code == 201


def test_empty_barcode_can_repeat(organization):
    ProductFactory(organization=organization, barcode="")
    ProductFactory(organization=organization, barcode="")

    assert Product.objects.filter(organization=organization, barcode="").count() == 2


def test_duplicate_barcode_rejected(org_client, organization):
    ProductFactory(organization=organization, barcode="123456789")

    response = org_client(Role.MANAGER).post(URL, _payload(organization), format="json")

    assert response.status_code == 400
    assert response.json()["error"]["details"]["barcode"][0]["code"] == "unique"


def test_negative_price_rejected_by_api(org_client, organization):
    response = org_client(Role.MANAGER).post(
        URL, _payload(organization, selling_price="-1.00"), format="json"
    )

    assert response.status_code == 400
    assert response.json()["error"]["details"]["selling_price"][0]["code"] == "min_value"


def test_negative_price_rejected_by_database(organization):
    with pytest.raises(IntegrityError):
        ProductFactory(organization=organization, purchase_price=Decimal("-1"))


def test_category_from_other_organization_rejected(org_client, organization, other_organization):
    foreign = CategoryFactory(organization=other_organization)

    response = org_client(Role.MANAGER).post(
        URL, _payload(organization, category=foreign.pk), format="json"
    )

    assert response.status_code == 400
    assert response.json()["error"]["details"]["category"][0]["code"] == "does_not_exist"


def test_inactive_category_rejected(org_client, organization):
    category = CategoryFactory(organization=organization, is_active=False)

    response = org_client(Role.MANAGER).post(
        URL, _payload(organization, category=category.pk), format="json"
    )

    assert response.status_code == 400
    assert response.json()["error"]["details"]["category"][0]["code"] == "inactive"


def test_delete_deactivates_product(org_client, organization):
    product = ProductFactory(organization=organization)

    response = org_client(Role.MANAGER).delete(f"{URL}{product.pk}/")

    assert response.status_code == 204
    product.refresh_from_db()
    assert product.is_active is False
    assert Product.objects.filter(pk=product.pk).exists()


def test_delete_unit_in_use_returns_409(org_client, organization):
    product = ProductFactory(organization=organization)

    response = org_client(Role.MANAGER).delete(f"/api/v1/units/{product.unit_id}/")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "in_use"
