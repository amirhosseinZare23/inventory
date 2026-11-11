import pytest
from django.core.management import call_command

pytestmark = pytest.mark.django_db


def test_schema_endpoint_returns_200(api_client):
    response = api_client.get("/api/schema/")
    assert response.status_code == 200
    assert b"openapi" in response.content


def test_swagger_ui_returns_200(api_client):
    response = api_client.get("/api/docs/")
    assert response.status_code == 200


def test_redoc_returns_200(api_client):
    response = api_client.get("/api/redoc/")
    assert response.status_code == 200


def test_schema_generation_has_no_warnings(tmp_path):
    # --fail-on-warn makes the command exit with an error on any schema warning.
    call_command(
        "spectacular", "--validate", "--fail-on-warn", "--file", str(tmp_path / "schema.yml")
    )
