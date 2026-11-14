import pytest

from apps.accounts.tests.factories import UserFactory
from apps.audit import actions
from apps.audit.services import record
from apps.organizations.models import Role
from apps.products.tests.factories import ProductFactory

pytestmark = pytest.mark.django_db

URL = "/api/v1/audit-logs/"


def _log(organization, resource=None, action=actions.PRODUCT_UPDATED):
    resource = resource or ProductFactory(organization=organization)
    return record(organization=organization, actor=UserFactory(), action=action, resource=resource)


def test_admin_can_list_audit_logs(org_client, organization):
    log = _log(organization)

    response = org_client(Role.ADMIN).get(URL)

    assert response.status_code == 200
    assert [row["id"] for row in response.json()["results"]] == [log.pk]
    assert response.json()["results"][0]["actor_email"] == log.actor.email


def test_manager_cannot_list_audit_logs(org_client):
    assert org_client(Role.MANAGER).get(URL).status_code == 403


def test_filter_by_resource(org_client, organization):
    product = ProductFactory(organization=organization)
    wanted = _log(organization, resource=product)
    _log(organization)

    response = org_client(Role.OWNER).get(
        URL, {"resource_type": "product", "resource_id": product.pk}
    )

    assert [row["id"] for row in response.json()["results"]] == [wanted.pk]


def test_filter_by_action(org_client, organization):
    wanted = _log(organization, action=actions.PRODUCT_CREATED)
    _log(organization, action=actions.PRODUCT_UPDATED)

    response = org_client(Role.OWNER).get(URL, {"action": actions.PRODUCT_CREATED})

    assert [row["id"] for row in response.json()["results"]] == [wanted.pk]


def test_only_current_organization_logs(org_client, other_organization):
    _log(other_organization)

    assert org_client(Role.OWNER).get(URL).json()["count"] == 0


def test_write_methods_return_405(org_client, organization):
    log = _log(organization)
    client = org_client(Role.OWNER)

    assert client.post(URL, {}).status_code == 405
    assert client.patch(f"{URL}{log.pk}/", {}).status_code == 405
    assert client.delete(f"{URL}{log.pk}/").status_code == 405
