"""No list endpoint may run more queries when it returns more rows (no N+1 queries)."""

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.organizations.models import Role
from tests.integration.test_workflows import TENANT_ENDPOINTS, _seed

pytestmark = pytest.mark.django_db

EXTRA_LISTS = [
    "/inventory/summary/",
    "/inventory/low-stock/",
    "/notifications/",
    "/reports/inventory-valuation/",
    "/reports/stock-movements/",
    "/reports/purchases/",
    "/reports/sales/",
]
PATHS = [path for path, _, _ in TENANT_ENDPOINTS] + EXTRA_LISTS


def _count(client, path):
    with CaptureQueriesContext(connection) as ctx:
        response = client.get(f"/api/v1{path}")
    assert response.status_code == 200, (path, response.content)
    return len(ctx.captured_queries)


def test_list_query_counts_do_not_grow_with_rows(org_client, organization):
    client = org_client(Role.OWNER)
    _seed(organization)
    few = {path: _count(client, path) for path in PATHS}

    for _ in range(4):
        _seed(organization)
    many = {path: _count(client, path) for path in PATHS}

    # "<=": a cached response (categories) may even need fewer queries the second time.
    grown = {path: (few[path], many[path]) for path in PATHS if many[path] > few[path]}
    assert grown == {}
