"""The serializer mixin must reject related IDs from another organization."""

import pytest
from rest_framework import serializers

from apps.organizations.models import Membership
from apps.organizations.tests.factories import MembershipFactory
from common.serializers import OrganizationScopedSerializerMixin

pytestmark = pytest.mark.django_db


class _Serializer(OrganizationScopedSerializerMixin, serializers.Serializer):
    membership = serializers.PrimaryKeyRelatedField(queryset=Membership.objects.all())


def test_related_id_from_same_organization_is_accepted(organization):
    membership = MembershipFactory(organization=organization)

    serializer = _Serializer(
        data={"membership": membership.id}, context={"organization": organization}
    )

    assert serializer.is_valid(), serializer.errors


def test_related_id_from_other_organization_is_rejected(organization, other_organization):
    foreign = MembershipFactory(organization=other_organization)

    serializer = _Serializer(
        data={"membership": foreign.id}, context={"organization": organization}
    )

    assert not serializer.is_valid()
    assert serializer.errors["membership"][0].code == "does_not_exist"


def test_without_organization_nothing_is_accepted(organization):
    membership = MembershipFactory(organization=organization)

    serializer = _Serializer(data={"membership": membership.id}, context={})

    assert not serializer.is_valid()


def test_missing_boolean_in_form_data_keeps_model_default(org_client):
    from apps.organizations.models import Role

    # Form-encoded body (not JSON) without is_active.
    response = org_client(Role.ADMIN).post("/api/v1/warehouses/", {"name": "W", "code": "W-1"})

    assert response.status_code == 201
    assert response.json()["is_active"] is True
