from unittest import mock

import pytest

from common.tasks import ping

pytestmark = pytest.mark.django_db


def test_health_returns_ok_without_authentication(api_client):
    with mock.patch("common.views._redis_status", return_value="ok"):
        response = api_client.get("/api/health/")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok", "redis": "ok"}


def test_health_reports_redis(api_client):
    with mock.patch("common.views._redis_status", return_value="error"):
        response = api_client.get("/api/health/")

    # Redis being down is reported but does not make the API unhealthy.
    assert response.status_code == 200
    assert response.json()["redis"] == "error"


def test_ping_task_runs():
    assert ping.delay().get(timeout=5) == "pong"
