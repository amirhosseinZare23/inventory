"""Fixtures shared by every test in the backend."""

import pytest
from rest_framework.test import APIClient

from apps.accounts.tests.factories import DEFAULT_PASSWORD, UserFactory
from apps.organizations.models import Role
from apps.organizations.tests.factories import MembershipFactory, OrganizationFactory


@pytest.fixture(autouse=True)
def _clear_cache():
    """The test cache lives in memory for the whole run; start every test empty."""
    from django.core.cache import cache

    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def user(db):
    return UserFactory()


@pytest.fixture
def auth_client(user):
    """A client authenticated without tokens; fast and enough for most API tests."""
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.fixture
def obtain_tokens(api_client):
    """Log in through the real token endpoint and return {"access", "refresh"}."""

    def _obtain(email, password=DEFAULT_PASSWORD):
        response = api_client.post(
            "/api/v1/auth/token/", {"email": email, "password": password}, format="json"
        )
        assert response.status_code == 200, response.content
        return response.json()

    return _obtain


@pytest.fixture
def organization(db):
    return OrganizationFactory()


@pytest.fixture
def other_organization(db):
    """A second tenant, used to prove that data does not leak between organizations."""
    return OrganizationFactory()


@pytest.fixture
def membership_factory(db):
    return MembershipFactory


@pytest.fixture
def org_client(organization):
    """Build a client for a new user with `role` in an organization.

    The client sends `X-Organization-ID` on every request. `client.user` and
    `client.organization` are attached for convenience.
    """

    def _make(role=Role.OWNER, org=None, user=None):
        org = org or organization
        user = user or UserFactory()
        MembershipFactory(user=user, organization=org, role=role)
        client = APIClient()
        client.force_authenticate(user=user)
        client.credentials(HTTP_X_ORGANIZATION_ID=str(org.id))
        client.user = user
        client.organization = org
        return client

    return _make
