import json
import logging

import pytest

from common.logging import JsonFormatter, RequestIdFilter, get_request_id

pytestmark = pytest.mark.django_db


def test_response_has_request_id_header(api_client):
    response = api_client.get("/api/health/")

    assert len(response["X-Request-ID"]) == 32


def test_request_id_is_reused_from_incoming_header(api_client):
    response = api_client.get("/api/health/", HTTP_X_REQUEST_ID="abc123-from-nginx")

    assert response["X-Request-ID"] == "abc123-from-nginx"


def test_invalid_incoming_request_id_is_replaced(api_client):
    response = api_client.get("/api/health/", HTTP_X_REQUEST_ID="<script>alert(1)</script>")

    assert response["X-Request-ID"] != "<script>alert(1)</script>"


def test_request_id_is_cleared_after_the_request(api_client):
    api_client.get("/api/health/")

    assert get_request_id() is None


def test_json_formatter_includes_request_id():
    record = logging.LogRecord(
        "app", logging.WARNING, __file__, 1, "Stock low for %s", ("BRG",), None
    )
    RequestIdFilter().filter(record)

    entry = json.loads(JsonFormatter().format(record))

    assert entry["message"] == "Stock low for BRG"
    assert entry["level"] == "WARNING"
    assert entry["request_id"] == "-"
