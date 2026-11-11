import re

import pytest
from django.core import mail

from apps.accounts.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

REQUEST_URL = "/api/v1/auth/password/reset/"
CONFIRM_URL = "/api/v1/auth/password/reset/confirm/"
NEW = "Reset-Pass-2026"


def _uid_and_token_from_email():
    body = mail.outbox[-1].body
    match = re.search(r"uid=([^&\s]+)&token=([^\s]+)", body)
    return match.group(1), match.group(2)


def test_reset_request_sends_email_for_existing_user(api_client):
    user = UserFactory()

    response = api_client.post(REQUEST_URL, {"email": user.email})

    assert response.status_code == 200
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == [user.email]
    assert "/reset-password?uid=" in mail.outbox[0].body


def test_reset_request_for_unknown_email_returns_200_and_sends_nothing(api_client):
    known = UserFactory()
    known_response = api_client.post(REQUEST_URL, {"email": known.email})
    mail.outbox.clear()

    response = api_client.post(REQUEST_URL, {"email": "ghost@example.com"})

    assert response.status_code == 200
    assert response.json() == known_response.json()
    assert mail.outbox == []


def test_reset_confirm_sets_new_password(api_client):
    user = UserFactory()
    api_client.post(REQUEST_URL, {"email": user.email})
    uid, token = _uid_and_token_from_email()

    response = api_client.post(CONFIRM_URL, {"uid": uid, "token": token, "new_password": NEW})

    assert response.status_code == 204
    user.refresh_from_db()
    assert user.check_password(NEW)


def test_reset_confirm_with_invalid_token_fails(api_client):
    user = UserFactory()
    api_client.post(REQUEST_URL, {"email": user.email})
    uid, _ = _uid_and_token_from_email()

    response = api_client.post(CONFIRM_URL, {"uid": uid, "token": "bad-token", "new_password": NEW})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_token"


def test_reset_token_cannot_be_reused(api_client):
    user = UserFactory()
    api_client.post(REQUEST_URL, {"email": user.email})
    uid, token = _uid_and_token_from_email()
    api_client.post(CONFIRM_URL, {"uid": uid, "token": token, "new_password": NEW})

    again = api_client.post(
        CONFIRM_URL, {"uid": uid, "token": token, "new_password": "Another-Pass-2026"}
    )

    assert again.status_code == 400
    assert again.json()["error"]["code"] == "invalid_token"


def test_reset_confirm_rejects_weak_password(api_client):
    user = UserFactory()
    api_client.post(REQUEST_URL, {"email": user.email})
    uid, token = _uid_and_token_from_email()

    response = api_client.post(CONFIRM_URL, {"uid": uid, "token": token, "new_password": "1"})

    assert response.status_code == 400
    assert "new_password" in response.json()["error"]["details"]
