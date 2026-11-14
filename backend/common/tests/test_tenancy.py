import pytest
from rest_framework.test import APIClient

from apps.accounts.tests.factories import UserFactory
from apps.organizations.models import Role
from apps.organizations.tests.factories import MembershipFactory

pytestmark = [pytest.mark.django_db, pytest.mark.urls("common.tests.tenancy_urls")]


def _client(user, organization_id=None):
    client = APIClient()
    client.force_authenticate(user=user)
    if organization_id is not None:
        client.credentials(HTTP_X_ORGANIZATION_ID=str(organization_id))
    return client


def test_unauthenticated_request_gets_401_before_tenant_check(organization):
    client = APIClient()
    client.credentials(HTTP_X_ORGANIZATION_ID=str(organization.id))

    assert client.get("/probe/").status_code == 401


def test_missing_header_returns_400(user):
    response = _client(user).get("/probe/")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "organization_required"


def test_non_numeric_header_returns_400(user):
    response = _client(user, "abc").get("/probe/")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "organization_required"


def test_non_member_returns_403(user, organization):
    response = _client(user, organization.id).get("/probe/")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "permission_denied"


def test_unknown_organization_returns_403(user):
    assert _client(user, 999999).get("/probe/").status_code == 403


def test_inactive_membership_returns_403(organization):
    membership = MembershipFactory(organization=organization, is_active=False)

    assert _client(membership.user, organization.id).get("/probe/").status_code == 403


def test_inactive_organization_returns_403(organization):
    membership = MembershipFactory(organization=organization)
    organization.is_active = False
    organization.save()

    assert _client(membership.user, organization.id).get("/probe/").status_code == 403


def test_queryset_is_filtered_by_organization(organization, other_organization):
    mine = MembershipFactory(organization=organization, role=Role.VIEWER)
    MembershipFactory(organization=organization)
    foreign = MembershipFactory(organization=other_organization)

    response = _client(mine.user, organization.id).get("/probe/")

    ids = {row["id"] for row in response.json()["results"]}
    assert mine.id in ids
    assert foreign.id not in ids
    assert len(ids) == 2


def test_object_of_other_organization_returns_404(organization, other_organization):
    mine = MembershipFactory(organization=organization, role=Role.OWNER)
    foreign = MembershipFactory(organization=other_organization)

    client = _client(mine.user, organization.id)

    assert client.get(f"/probe/{foreign.id}/").status_code == 404
    assert client.patch(f"/probe/{foreign.id}/", {"role": "VIEWER"}).status_code == 404
    assert client.delete(f"/probe/{foreign.id}/").status_code == 404


@pytest.mark.parametrize(
    ("role", "list_status", "patch_status", "delete_status"),
    [
        (Role.OWNER, 200, 200, 204),
        (Role.ADMIN, 200, 200, 403),
        (Role.MANAGER, 200, 200, 403),
        (Role.OPERATOR, 200, 403, 403),
        (Role.VIEWER, 200, 403, 403),
    ],
)
def test_role_permission_allows_and_denies_by_action(
    organization, role, list_status, patch_status, delete_status
):
    member = MembershipFactory(organization=organization, role=role)
    target = MembershipFactory(organization=organization)
    client = _client(member.user, organization.id)

    assert client.get("/probe/").status_code == list_status
    assert client.patch(f"/probe/{target.id}/", {"role": "VIEWER"}).status_code == patch_status
    assert client.delete(f"/probe/{target.id}/").status_code == delete_status


def test_view_without_role_map_is_denied(organization):
    member = MembershipFactory(organization=organization, role=Role.OWNER)

    assert _client(member.user, organization.id).get("/no-role-map/").status_code == 403


def test_org_client_fixture_sends_header(org_client):
    client = org_client(Role.VIEWER)

    assert client.get("/probe/").status_code == 200


def test_user_with_two_organizations_sees_only_selected(organization, other_organization):
    user = UserFactory()
    MembershipFactory(user=user, organization=organization, role=Role.VIEWER)
    MembershipFactory(user=user, organization=other_organization, role=Role.VIEWER)

    first = _client(user, organization.id).get("/probe/").json()["results"]
    second = _client(user, other_organization.id).get("/probe/").json()["results"]

    assert {r["id"] for r in first}.isdisjoint({r["id"] for r in second})
