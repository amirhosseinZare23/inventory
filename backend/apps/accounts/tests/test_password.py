import pytest
from rest_framework.test import APIClient

from apps.accounts.tests.factories import DEFAULT_PASSWORD

pytestmark = pytest.mark.django_db

CHANGE_URL = "/api/v1/auth/password/change/"
NEW = "Brand-New-Pass-77"


def test_change_password_success_allows_login_with_new_password(auth_client, user, api_client):
    response = auth_client.post(CHANGE_URL, {"old_password": DEFAULT_PASSWORD, "new_password": NEW})

    assert response.status_code == 204
    login = api_client.post("/api/v1/auth/token/", {"email": user.email, "password": NEW})
    assert login.status_code == 200


def test_change_password_with_wrong_old_password_fails(auth_client):
    response = auth_client.post(CHANGE_URL, {"old_password": "wrong", "new_password": NEW})

    assert response.status_code == 400
    details = response.json()["error"]["details"]
    assert details["old_password"][0]["code"] == "invalid_password"


def test_change_password_rejects_weak_password(auth_client):
    response = auth_client.post(CHANGE_URL, {"old_password": DEFAULT_PASSWORD, "new_password": "1"})

    assert response.status_code == 400
    assert "new_password" in response.json()["error"]["details"]


def test_change_password_blacklists_existing_refresh_tokens(user, obtain_tokens):
    tokens = obtain_tokens(user.email)
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")

    client.post(CHANGE_URL, {"old_password": DEFAULT_PASSWORD, "new_password": NEW})

    refresh = APIClient().post("/api/v1/auth/token/refresh/", {"refresh": tokens["refresh"]})
    assert refresh.status_code == 401
