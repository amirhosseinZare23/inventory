from unittest import mock

import pytest
from rest_framework.throttling import SimpleRateThrottle

pytestmark = pytest.mark.django_db

TOKEN_URL = "/api/v1/auth/token/"


@pytest.fixture
def strict_auth_limit():
    # The rates are read when the throttle is created, so the class dict is patched.
    with mock.patch.dict(SimpleRateThrottle.THROTTLE_RATES, {"auth": "3/min"}):
        yield


def test_login_is_throttled_after_limit(api_client, user, strict_auth_limit):
    statuses = [
        api_client.post(TOKEN_URL, {"email": user.email, "password": "wrong"}).status_code
        for _ in range(4)
    ]

    assert statuses == [401, 401, 401, 429]


def test_throttled_response_uses_error_format(api_client, user, strict_auth_limit):
    for _ in range(3):
        api_client.post(TOKEN_URL, {"email": user.email, "password": "wrong"})

    response = api_client.post(TOKEN_URL, {"email": user.email, "password": "wrong"})

    assert response.status_code == 429
    error = response.json()["error"]
    assert error["code"] == "throttled"
    assert error["details"]["wait_seconds"] > 0
    assert "Retry-After" in response.headers
