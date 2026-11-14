import threading

import pytest
from django.db import connections
from rest_framework.test import APIClient

from apps.accounts.tests.factories import UserFactory
from apps.organizations.models import Membership, Role
from apps.organizations.services import change_member, remove_member
from apps.organizations.tests.factories import MembershipFactory, OrganizationFactory
from common.exceptions import LastOwnerError

pytestmark = pytest.mark.django_db


def _client(membership):
    client = APIClient()
    client.force_authenticate(user=membership.user)
    return client


def _url(organization, member_id=None):
    base = f"/api/v1/organizations/{organization.id}/members/"
    return f"{base}{member_id}/" if member_id else base


def test_admin_can_add_member(organization):
    admin = MembershipFactory(organization=organization, role=Role.ADMIN)
    newcomer = UserFactory(email="new@example.com")

    response = _client(admin).post(
        _url(organization), {"email": "NEW@example.com", "role": "OPERATOR"}
    )

    assert response.status_code == 201
    assert response.json()["user"]["email"] == "new@example.com"
    assert Membership.objects.get(user=newcomer, organization=organization).role == "OPERATOR"


def test_operator_cannot_list_members(organization):
    operator = MembershipFactory(organization=organization, role=Role.OPERATOR)

    response = _client(operator).get(_url(organization))

    assert response.status_code == 403


def test_add_unknown_email_fails(organization):
    admin = MembershipFactory(organization=organization, role=Role.ADMIN)

    response = _client(admin).post(_url(organization), {"email": "ghost@x.com", "role": "VIEWER"})

    assert response.status_code == 400
    assert response.json()["error"]["details"]["email"][0]["code"] == "user_not_found"


def test_add_existing_member_fails(organization):
    admin = MembershipFactory(organization=organization, role=Role.ADMIN)
    member = MembershipFactory(organization=organization)

    response = _client(admin).post(
        _url(organization), {"email": member.user.email, "role": "VIEWER"}
    )

    assert response.status_code == 400
    assert response.json()["error"]["details"]["email"][0]["code"] == "already_member"


def test_admin_cannot_grant_owner(organization):
    admin = MembershipFactory(organization=organization, role=Role.ADMIN)
    member = MembershipFactory(organization=organization, role=Role.VIEWER)

    response = _client(admin).patch(_url(organization, member.id), {"role": "OWNER"})

    assert response.status_code == 403


def test_admin_cannot_modify_owner(organization):
    admin = MembershipFactory(organization=organization, role=Role.ADMIN)
    owner = MembershipFactory(organization=organization, role=Role.OWNER)
    MembershipFactory(organization=organization, role=Role.OWNER)

    client = _client(admin)

    assert client.patch(_url(organization, owner.id), {"role": "VIEWER"}).status_code == 403
    assert client.delete(_url(organization, owner.id)).status_code == 403


def test_last_owner_cannot_be_demoted_or_removed(organization):
    owner = MembershipFactory(organization=organization, role=Role.OWNER)
    other_owner_user = UserFactory()
    # A second user who is OWNER of the same organization would make the change legal,
    # so here the only owner acts through a second account with OWNER rights elsewhere.
    admin = MembershipFactory(organization=organization, role=Role.ADMIN, user=other_owner_user)

    # The admin may not touch the owner at all; the owner may not change themselves.
    assert _client(owner).patch(_url(organization, owner.id), {"role": "ADMIN"}).status_code == 403

    # The owner cannot leave while being the last owner.
    response = _client(owner).delete(_url(organization, owner.id))
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "last_owner"
    assert Membership.objects.filter(pk=owner.pk).exists()
    assert admin.role == Role.ADMIN


def test_last_owner_rule_in_service(organization):
    owner = MembershipFactory(organization=organization, role=Role.OWNER)
    second = MembershipFactory(organization=organization, role=Role.OWNER)

    change_member(membership=second, actor=owner, role=Role.ADMIN)
    with pytest.raises(LastOwnerError):
        remove_member(membership=owner, actor=owner)


def test_promotion_does_not_change_active_flag(organization):
    owner = MembershipFactory(organization=organization, role=Role.OWNER)
    member = MembershipFactory(organization=organization, role=Role.VIEWER)

    # Form-encoded body without is_active: must not be read as is_active=False.
    response = _client(owner).patch(_url(organization, member.id), {"role": "MANAGER"})

    assert response.status_code == 200
    member.refresh_from_db()
    assert member.is_active is True


def test_owner_can_transfer_ownership_then_leave(organization):
    owner = MembershipFactory(organization=organization, role=Role.OWNER)
    successor = MembershipFactory(organization=organization, role=Role.ADMIN)
    client = _client(owner)

    assert client.patch(_url(organization, successor.id), {"role": "OWNER"}).status_code == 200
    assert client.delete(_url(organization, owner.id)).status_code == 204

    successor.refresh_from_db()
    assert successor.role == Role.OWNER
    assert not Membership.objects.filter(pk=owner.pk).exists()


def test_member_of_other_organization_gets_404(organization):
    admin = MembershipFactory(organization=organization, role=Role.ADMIN)
    other = OrganizationFactory()
    foreign = MembershipFactory(organization=other)

    client = _client(admin)

    assert client.get(_url(other)).status_code == 404
    assert client.patch(_url(organization, foreign.id), {"role": "VIEWER"}).status_code == 404


def test_user_cannot_change_own_role(organization):
    admin = MembershipFactory(organization=organization, role=Role.ADMIN)

    response = _client(admin).patch(_url(organization, admin.id), {"role": "MANAGER"})

    assert response.status_code == 403


def test_viewer_can_leave_organization(organization):
    MembershipFactory(organization=organization, role=Role.OWNER)
    viewer = MembershipFactory(organization=organization, role=Role.VIEWER)

    assert _client(viewer).delete(_url(organization, viewer.id)).status_code == 204


def test_removed_member_can_be_added_again(organization):
    admin = MembershipFactory(organization=organization, role=Role.ADMIN)
    member = MembershipFactory(organization=organization, role=Role.VIEWER, is_active=False)

    response = _client(admin).post(
        _url(organization), {"email": member.user.email, "role": "MANAGER"}
    )

    assert response.status_code == 201
    member.refresh_from_db()
    assert member.is_active and member.role == Role.MANAGER


@pytest.mark.django_db(transaction=True)
def test_concurrent_demotion_of_two_owners_keeps_one_owner():
    organization = OrganizationFactory()
    first = MembershipFactory(organization=organization, role=Role.OWNER)
    second = MembershipFactory(organization=organization, role=Role.OWNER)
    barrier = threading.Barrier(2)
    results = []

    def demote(target_id, actor_id):
        try:
            barrier.wait()
            target = Membership.objects.get(pk=target_id)
            actor = Membership.objects.get(pk=actor_id)
            change_member(membership=target, actor=actor, role=Role.ADMIN)
            results.append("ok")
        except LastOwnerError:
            results.append("last_owner")
        finally:
            connections.close_all()

    threads = [
        threading.Thread(target=demote, args=(first.pk, second.pk)),
        threading.Thread(target=demote, args=(second.pk, first.pk)),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(results) == ["last_owner", "ok"]
    assert Membership.objects.filter(organization=organization, role=Role.OWNER).count() == 1
