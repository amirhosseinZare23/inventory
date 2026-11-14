import pytest

pytestmark = pytest.mark.django_db

URL = "/api/v1/users/me/"


def test_me_requires_authentication(api_client):
    assert api_client.get(URL).status_code == 401


def test_me_returns_current_user(auth_client, user):
    response = auth_client.get(URL)

    assert response.status_code == 200
    assert response.json()["email"] == user.email


def test_patch_updates_full_name_and_language(auth_client, user):
    response = auth_client.patch(URL, {"full_name": "New Name", "preferred_language": "en"})

    assert response.status_code == 200
    user.refresh_from_db()
    assert user.full_name == "New Name"
    assert user.preferred_language == "en"


def test_patch_cannot_change_email(auth_client, user):
    original = user.email

    auth_client.patch(URL, {"email": "changed@example.com"})

    user.refresh_from_db()
    assert user.email == original


def test_patch_rejects_unknown_language(auth_client):
    response = auth_client.patch(URL, {"preferred_language": "de"})

    assert response.status_code == 400
    assert response.json()["error"]["details"]["preferred_language"][0]["code"] == "invalid_choice"


def test_put_is_not_allowed(auth_client):
    assert auth_client.put(URL, {"full_name": "x"}).status_code == 405
