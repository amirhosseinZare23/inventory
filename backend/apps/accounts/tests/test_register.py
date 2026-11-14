import pytest

from apps.accounts.models import User
from apps.accounts.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

URL = "/api/v1/auth/register/"
STRONG = "Correct-Horse-91"


def test_register_creates_user_and_returns_201(api_client):
    response = api_client.post(
        URL, {"email": "Sara@Example.com", "full_name": "Sara", "password": STRONG}
    )

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "sara@example.com"
    assert body["full_name"] == "Sara"
    assert body["preferred_language"] == "fa"
    assert User.objects.filter(email="sara@example.com").exists()


def test_register_hashes_password(api_client):
    api_client.post(URL, {"email": "a@example.com", "password": STRONG})

    user = User.objects.get(email="a@example.com")
    assert user.password != STRONG
    assert user.check_password(STRONG)


def test_register_rejects_duplicate_email_case_insensitive(api_client):
    UserFactory(email="taken@example.com")

    response = api_client.post(URL, {"email": "TAKEN@example.com", "password": STRONG})

    assert response.status_code == 400
    assert response.json()["error"]["details"]["email"][0]["code"] == "unique"


def test_register_rejects_weak_password(api_client):
    response = api_client.post(URL, {"email": "b@example.com", "password": "123"})

    assert response.status_code == 400
    assert "password" in response.json()["error"]["details"]
    assert not User.objects.filter(email="b@example.com").exists()


def test_register_response_has_no_password(api_client):
    response = api_client.post(URL, {"email": "c@example.com", "password": STRONG})

    assert "password" not in response.json()
