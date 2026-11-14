from unittest import mock

import pytest
from django.core.cache import cache
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.organizations.models import Role
from apps.products.tests.factories import CategoryFactory
from apps.purchases.tests.factories import PurchaseOrderFactory
from common.cache import safe_get

pytestmark = pytest.mark.django_db

CATEGORIES = "/api/v1/categories/"
DASHBOARD = "/api/v1/reports/dashboard/"


@pytest.fixture(autouse=True)
def clear_cache():
    cache.clear()


def _category_queries(client):
    with CaptureQueriesContext(connection) as ctx:
        response = client.get(CATEGORIES)
    assert response.status_code == 200
    return [q["sql"] for q in ctx.captured_queries if "products_category" in q["sql"]], response


def test_category_list_is_served_from_cache_on_second_call(org_client, organization):
    CategoryFactory(organization=organization)
    client = org_client(Role.VIEWER)

    first_queries, first = _category_queries(client)
    second_queries, second = _category_queries(client)

    assert first_queries
    assert second_queries == []
    assert first.json() == second.json()


def test_category_cache_invalidated_on_create_update_delete(
    org_client, organization, django_capture_on_commit_callbacks
):
    client = org_client(Role.MANAGER)
    client.get(CATEGORIES)

    with django_capture_on_commit_callbacks(execute=True):
        created = client.post(CATEGORIES, {"name": "Motors"}).json()
    assert client.get(CATEGORIES).json()["count"] == 1

    with django_capture_on_commit_callbacks(execute=True):
        client.patch(f"{CATEGORIES}{created['id']}/", {"name": "Engines"})
    assert client.get(CATEGORIES).json()["results"][0]["name"] == "Engines"

    with django_capture_on_commit_callbacks(execute=True):
        client.delete(f"{CATEGORIES}{created['id']}/")
    assert client.get(CATEGORIES).json()["results"][0]["is_active"] is False


def test_cache_is_isolated_per_organization(org_client, organization, other_organization):
    CategoryFactory(organization=organization, name="Mine")
    CategoryFactory(organization=other_organization, name="Theirs")

    mine = org_client(Role.VIEWER).get(CATEGORIES).json()["results"]
    theirs = org_client(Role.VIEWER, org=other_organization).get(CATEGORIES).json()["results"]

    assert [c["name"] for c in mine] == ["Mine"]
    assert [c["name"] for c in theirs] == ["Theirs"]


def test_dashboard_summary_cached_for_ttl(org_client, organization):
    client = org_client(Role.VIEWER)
    assert client.get(DASHBOARD).json()["purchases_awaiting_approval"] == 0

    PurchaseOrderFactory(organization=organization, status="SUBMITTED")

    # Within the time-to-live the cached value is returned.
    assert client.get(DASHBOARD).json()["purchases_awaiting_approval"] == 0
    cache.clear()  # the same as the 60 seconds running out
    assert client.get(DASHBOARD).json()["purchases_awaiting_approval"] == 1


def test_broken_cache_is_treated_as_miss(org_client, organization):
    CategoryFactory(organization=organization)

    with (
        mock.patch("django.core.cache.cache.get", side_effect=ConnectionError("redis down")),
        mock.patch("django.core.cache.cache.set", side_effect=ConnectionError("redis down")),
    ):
        response = org_client(Role.VIEWER).get(CATEGORIES)

    assert response.status_code == 200
    assert safe_get("anything") is None


def test_api_works_when_throttle_cache_is_down(api_client):
    with mock.patch("django.core.cache.cache.get", side_effect=ConnectionError("redis down")):
        response = api_client.get("/api/health/")

    assert response.status_code == 200
