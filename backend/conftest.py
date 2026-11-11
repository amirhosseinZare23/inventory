"""Fixtures shared by every test in the backend."""

import pytest
from rest_framework.test import APIClient

from apps.accounts.tests.factories import DEFAULT_PASSWORD, UserFactory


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
