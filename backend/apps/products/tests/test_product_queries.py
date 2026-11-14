from decimal import Decimal

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.organizations.models import Role
from apps.products.tests.factories import CategoryFactory, ProductFactory

pytestmark = pytest.mark.django_db

URL = "/api/v1/products/"


def _ids(response):
    return [row["id"] for row in response.json()["results"]]


def test_filter_by_category(org_client, organization):
    category = CategoryFactory(organization=organization)
    inside = ProductFactory(organization=organization, category=category)
    ProductFactory(organization=organization)

    response = org_client(Role.VIEWER).get(URL, {"category": category.pk})

    assert _ids(response) == [inside.pk]


def test_filter_by_price_range(org_client, organization):
    cheap = ProductFactory(organization=organization, selling_price=Decimal("5"))
    middle = ProductFactory(organization=organization, selling_price=Decimal("50"))
    ProductFactory(organization=organization, selling_price=Decimal("500"))
    client = org_client(Role.VIEWER)

    assert _ids(client.get(URL, {"min_price": "10", "max_price": "100"})) == [middle.pk]
    assert _ids(client.get(URL, {"max_price": "5"})) == [cheap.pk]


def test_search_matches_name_sku_and_barcode(org_client, organization):
    by_name = ProductFactory(organization=organization, name="Electric Motor")
    by_sku = ProductFactory(organization=organization, sku="MTR-900")
    by_barcode = ProductFactory(organization=organization, barcode="99887766")
    ProductFactory(organization=organization, name="Sensor")
    client = org_client(Role.VIEWER)

    assert _ids(client.get(URL, {"search": "motor"})) == [by_name.pk]
    assert _ids(client.get(URL, {"search": "mtr-9"})) == [by_sku.pk]
    assert _ids(client.get(URL, {"search": "998877"})) == [by_barcode.pk]


def test_ordering_by_name_descending(org_client, organization):
    a = ProductFactory(organization=organization, name="Alpha")
    b = ProductFactory(organization=organization, name="Beta")

    response = org_client(Role.VIEWER).get(URL, {"ordering": "-name"})

    assert _ids(response) == [b.pk, a.pk]


def test_pagination_page_size_and_maximum(org_client, organization):
    ProductFactory.create_batch(25, organization=organization)
    client = org_client(Role.VIEWER)

    default = client.get(URL).json()
    small = client.get(URL, {"page_size": 5, "page": 2}).json()
    huge = client.get(URL, {"page_size": 1000}).json()

    assert default["count"] == 25 and len(default["results"]) == 20
    assert len(small["results"]) == 5 and small["previous"] is not None
    assert len(huge["results"]) == 25  # capped at 100, all 25 fit


def _query_count(client):
    with CaptureQueriesContext(connection) as ctx:
        response = client.get(URL)
    assert response.status_code == 200
    return len(ctx.captured_queries)


def test_product_list_query_count_is_constant(org_client, organization):
    client = org_client(Role.VIEWER)
    category = CategoryFactory(organization=organization)
    ProductFactory.create_batch(2, organization=organization, category=category)
    with_two = _query_count(client)

    ProductFactory.create_batch(18, organization=organization, category=category)
    with_twenty = _query_count(client)

    assert with_two == with_twenty
