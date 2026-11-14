from unittest import mock

import pytest

from apps.organizations.models import Membership, Organization, Role
from apps.organizations.tests.factories import MembershipFactory

pytestmark = pytest.mark.django_db

URL = "/api/v1/organizations/"


def test_create_organization_makes_creator_owner(auth_client, user):
    response = auth_client.post(URL, {"name": "Acme Trading"})

    assert response.status_code == 201
    body = response.json()
    assert body["slug"] == "acme-trading"
    assert body["my_role"] == "OWNER"
    assert Membership.objects.get(user=user, organization_id=body["id"]).role == Role.OWNER


def test_create_generates_unique_slug(auth_client):
    first = auth_client.post(URL, {"name": "Acme"}).json()
    second = auth_client.post(URL, {"name": "Acme"}).json()

    assert first["slug"] == "acme"
    assert second["slug"] == "acme-2"


def test_create_is_atomic(auth_client):
    with mock.patch.object(Membership.objects, "create", side_effect=RuntimeError("boom")):
        with pytest.raises(RuntimeError):
            auth_client.post(URL, {"name": "Broken"})

    assert not Organization.objects.filter(name="Broken").exists()


def test_list_returns_only_my_organizations(auth_client, user):
    mine = MembershipFactory(user=user, role=Role.VIEWER).organization
    MembershipFactory()  # someone else's organization
    MembershipFactory(user=user, is_active=False)  # inactive membership

    response = auth_client.get(URL)

    assert response.status_code == 200
    assert [o["id"] for o in response.json()["results"]] == [mine.id]
    assert response.json()["results"][0]["my_role"] == "VIEWER"


def test_retrieve_other_organization_returns_404(auth_client):
    other = MembershipFactory().organization

    assert auth_client.get(f"{URL}{other.id}/").status_code == 404


def test_admin_can_rename_organization(auth_client, user):
    organization = MembershipFactory(user=user, role=Role.ADMIN).organization

    response = auth_client.patch(f"{URL}{organization.id}/", {"name": "Renamed"})

    assert response.status_code == 200
    organization.refresh_from_db()
    assert organization.name == "Renamed"


def test_viewer_cannot_update_organization(auth_client, user):
    organization = MembershipFactory(user=user, role=Role.VIEWER).organization

    response = auth_client.patch(f"{URL}{organization.id}/", {"name": "Hacked"})

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "permission_denied"


def test_slug_is_read_only(auth_client, user):
    organization = MembershipFactory(user=user, role=Role.OWNER).organization
    original = organization.slug

    auth_client.patch(f"{URL}{organization.id}/", {"slug": "changed"})

    organization.refresh_from_db()
    assert organization.slug == original


def test_me_includes_memberships(auth_client, user):
    organization = MembershipFactory(user=user, role=Role.MANAGER).organization

    response = auth_client.get("/api/v1/users/me/")

    assert response.json()["memberships"] == [
        {
            "organization": {
                "id": organization.id,
                "name": organization.name,
                "slug": organization.slug,
            },
            "role": "MANAGER",
        }
    ]


def test_unauthenticated_cannot_list(api_client):
    assert api_client.get(URL).status_code == 401
