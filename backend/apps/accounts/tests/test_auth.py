import pytest
from rest_framework.test import APIClient

from apps.accounts.tests.factories import DEFAULT_PASSWORD, UserFactory

pytestmark = pytest.mark.django_db

TOKEN_URL = "/api/v1/auth/token/"
REFRESH_URL = "/api/v1/auth/token/refresh/"
LOGOUT_URL = "/api/v1/auth/logout/"


def test_login_returns_access_and_refresh(api_client, user):
    response = api_client.post(TOKEN_URL, {"email": user.email, "password": DEFAULT_PASSWORD})

    assert response.status_code == 200
    assert {"access", "refresh"} <= response.json().keys()


def test_login_with_wrong_password_returns_401(api_client, user):
    wrong = api_client.post(TOKEN_URL, {"email": user.email, "password": "nope"})
    unknown = api_client.post(TOKEN_URL, {"email": "ghost@example.com", "password": "nope"})

    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_login_is_case_insensitive_on_email(api_client):
    UserFactory(email="mixed@example.com")

    response = api_client.post(
        TOKEN_URL, {"email": "MIXED@Example.com", "password": DEFAULT_PASSWORD}
    )

    assert response.status_code == 200


def test_inactive_user_cannot_login(api_client):
    user = UserFactory(is_active=False)

    response = api_client.post(TOKEN_URL, {"email": user.email, "password": DEFAULT_PASSWORD})

    assert response.status_code == 401


def test_refresh_returns_new_tokens_and_blacklists_old_refresh(api_client, user, obtain_tokens):
    tokens = obtain_tokens(user.email)

    first = api_client.post(REFRESH_URL, {"refresh": tokens["refresh"]})
    assert first.status_code == 200
    assert {"access", "refresh"} <= first.json().keys()

    reused = api_client.post(REFRESH_URL, {"refresh": tokens["refresh"]})
    assert reused.status_code == 401


def test_logout_blacklists_refresh_token(user, obtain_tokens):
    tokens = obtain_tokens(user.email)
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")

    response = client.post(LOGOUT_URL, {"refresh": tokens["refresh"]})
    assert response.status_code == 204

    after = APIClient().post(REFRESH_URL, {"refresh": tokens["refresh"]})
    assert after.status_code == 401


def test_logout_rejects_invalid_refresh_token(auth_client):
    response = auth_client.post(LOGOUT_URL, {"refresh": "not-a-token"})

    assert response.status_code == 400
    assert response.json()["error"]["details"]["refresh"][0]["code"] == "invalid_token"


@pytest.mark.urls("common.tests.urls")
def test_protected_endpoint_requires_token(user, obtain_tokens):
    client = APIClient()
    assert client.get("/test/protected/").status_code == 401

    client.credentials(HTTP_AUTHORIZATION="Bearer invalid")
    assert client.get("/test/protected/").status_code == 401

    tokens = obtain_tokens(user.email)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    assert client.get("/test/protected/").status_code == 200
