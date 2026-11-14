import pytest
from django.db import IntegrityError

from apps.accounts.tests.factories import UserFactory
from apps.organizations.models import Role
from apps.organizations.tests.factories import MembershipFactory, OrganizationFactory

pytestmark = pytest.mark.django_db


def test_user_cannot_have_two_memberships_in_one_organization():
    membership = MembershipFactory()

    with pytest.raises(IntegrityError):
        MembershipFactory(user=membership.user, organization=membership.organization)


def test_user_can_belong_to_two_organizations_with_different_roles():
    user = UserFactory()

    MembershipFactory(user=user, role=Role.OWNER)
    MembershipFactory(user=user, role=Role.VIEWER)

    assert set(user.memberships.values_list("role", flat=True)) == {"OWNER", "VIEWER"}


def test_slug_is_unique():
    OrganizationFactory(slug="acme")

    with pytest.raises(IntegrityError):
        OrganizationFactory(slug="acme")
