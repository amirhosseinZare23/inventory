"""Rules for the API documentation, checked on the generated OpenAPI schema."""

import pytest
import yaml
from django.core.management import call_command

pytestmark = pytest.mark.django_db

METHODS = {"get", "post", "put", "patch", "delete"}
# Paths that work without an organization header.
NO_ORGANIZATION = (
    "/api/health/",
    "/api/v1/auth/",
    "/api/v1/users/me/",
    "/api/v1/organizations/",
)


@pytest.fixture(scope="module")
def schema(django_db_blocker, tmp_path_factory):
    path = tmp_path_factory.mktemp("schema") / "schema.yml"
    with django_db_blocker.unblock():
        call_command("spectacular", "--file", str(path))
    return yaml.safe_load(path.read_text())


def _operations(schema):
    for path, item in schema["paths"].items():
        for method, operation in item.items():
            if method in METHODS:
                yield path, method, operation


def test_every_operation_has_summary_and_tag(schema):
    missing = [
        f"{method.upper()} {path}"
        for path, method, op in _operations(schema)
        if not op.get("summary") or not op.get("tags")
    ]
    assert missing == []


def test_every_tenant_operation_documents_organization_header(schema):
    missing = []
    for path, method, op in _operations(schema):
        if path.startswith(NO_ORGANIZATION):
            continue
        names = {p["name"] for p in op.get("parameters", []) if p.get("in") == "header"}
        if "X-Organization-ID" not in names:
            missing.append(f"{method.upper()} {path}")
    assert missing == []


def test_every_write_operation_documents_errors(schema):
    missing = [
        f"{method.upper()} {path}"
        for path, method, op in _operations(schema)
        if method != "get" and not any(code.startswith("4") for code in op.get("responses", {}))
    ]
    assert missing == []


def test_tags_are_declared(schema):
    declared = {tag["name"] for tag in schema.get("tags", [])}
    used = {tag for _, _, op in _operations(schema) for tag in op.get("tags", [])}
    assert used <= declared, used - declared
