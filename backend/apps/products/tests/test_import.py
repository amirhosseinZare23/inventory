import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.organizations.models import Role
from apps.products.models import ImportStatus, Product, ProductImport
from apps.products.tests.factories import CategoryFactory, ProductFactory, UnitFactory

pytestmark = pytest.mark.django_db

URL = "/api/v1/products/import/"
HEADER = "name,sku,barcode,category,unit,purchase_price,selling_price,minimum_stock\n"


@pytest.fixture(autouse=True)
def media_root(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def refs(organization):
    UnitFactory(organization=organization, name="piece")
    CategoryFactory(organization=organization, name="Bearings")


def _upload(client, text, name="products.csv"):
    return client.post(
        URL, {"file": SimpleUploadedFile(name, text.encode(), "text/csv")}, format="multipart"
    )


def _run(client, text, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        created = _upload(client, text)
    assert created.status_code == 202, created.content
    return client.get(f"{URL}{created.json()['id']}/").json()


def test_valid_file_creates_products(
    org_client, organization, refs, django_capture_on_commit_callbacks
):
    text = HEADER + "Bearing,brg-1,,Bearings,piece,12.50,18.00,20\nMotor,MTR-1,,,piece,,,\n"

    result = _run(org_client(Role.MANAGER), text, django_capture_on_commit_callbacks)

    assert result["status"] == "DONE"
    assert (result["total_rows"], result["created_count"], result["errors"]) == (2, 2, [])
    bearing = Product.objects.get(organization=organization, sku="BRG-1")
    assert bearing.category.name == "Bearings"
    assert str(bearing.selling_price) == "18.00"


def test_mixed_file_reports_row_errors_and_creates_valid_rows(
    org_client, organization, refs, django_capture_on_commit_callbacks
):
    ProductFactory(organization=organization, sku="TAKEN")
    text = (
        HEADER
        + "Good,G-1,,,piece,1,2,0\n"
        + "Taken,TAKEN,,,piece,1,2,0\n"
        + "Bad unit,B-1,,,litre,1,2,0\n"
        + "Negative,N-1,,,piece,-5,2,0\n"
        + "Again,G-1,,,piece,1,2,0\n"
        + "Bad category,C-1,,Ghosts,piece,1,2,0\n"
    )

    result = _run(org_client(Role.MANAGER), text, django_capture_on_commit_callbacks)

    assert result["created_count"] == 1
    errors = {e["row"]: e["errors"] for e in result["errors"]}
    assert errors[3]["sku"] == ["unique"]
    assert "unit" in errors[4]
    assert errors[5]["purchase_price"] == ["min_value"]
    assert errors[6]["sku"] == ["duplicate_in_file"]
    assert errors[7]["category"] == ["does_not_exist"]


def test_missing_columns_reported(org_client, refs, django_capture_on_commit_callbacks):
    result = _run(
        org_client(Role.MANAGER), "name,barcode\nX,1\n", django_capture_on_commit_callbacks
    )

    assert result["created_count"] == 0
    assert result["errors"][0]["errors"]["header"] == ["missing_sku", "missing_unit"]


def test_non_csv_file_rejected(org_client):
    response = _upload(org_client(Role.MANAGER), "x", name="products.xlsx")

    assert response.status_code == 400
    assert response.json()["error"]["details"]["file"][0]["code"] == "invalid_type"


def test_other_organization_import_returns_404(org_client, other_organization):
    product_import = ProductImport.objects.create(
        organization=other_organization,
        requested_by=org_client(Role.OWNER, org=other_organization).user,
        file=SimpleUploadedFile("a.csv", b"x"),
        status=ImportStatus.DONE,
    )

    assert org_client(Role.OWNER).get(f"{URL}{product_import.pk}/").status_code == 404


def test_viewer_cannot_import(org_client):
    assert _upload(org_client(Role.VIEWER), HEADER).status_code == 403
