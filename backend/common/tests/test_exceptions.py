import pytest

pytestmark = [pytest.mark.django_db, pytest.mark.urls("common.tests.urls")]


def test_validation_error_format(api_client):
    response = api_client.post("/test/validation/", {"quantity": 0}, format="json")

    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["details"]["quantity"][0]["code"] == "min_value"
    assert error["details"]["quantity"][0]["message"]


def test_not_authenticated_format(api_client):
    response = api_client.get("/test/protected/")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_authenticated"


def test_not_found_format(api_client):
    response = api_client.get("/api/v1/does-not-exist/")

    # Unknown URLs are handled by Django, not DRF. The DRF format applies to API views.
    assert response.status_code == 404


def test_business_error_format(api_client):
    response = api_client.post("/test/business/")

    assert response.status_code == 409
    assert response.json() == {
        "error": {
            "code": "test_rule",
            "message": "Something is not allowed.",
            "details": {"limit": 5},
        }
    }
