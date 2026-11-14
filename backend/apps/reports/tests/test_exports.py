from decimal import Decimal
from io import BytesIO
from unittest import mock

import pytest
from openpyxl import load_workbook

from apps.accounts.tests.factories import UserFactory
from apps.inventory.models import MovementType
from apps.inventory.services import increase_stock
from apps.notifications.models import Notification
from apps.organizations.models import Role
from apps.products.tests.factories import ProductFactory
from apps.reports.models import ExportStatus, ReportExport
from apps.reports.tasks import generate_export
from apps.warehouses.tests.factories import WarehouseFactory

pytestmark = pytest.mark.django_db

URL = "/api/v1/reports/exports/"


@pytest.fixture(autouse=True)
def media_root(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def stocked(organization):
    product = ProductFactory(organization=organization, sku="BRG", purchase_price=Decimal("12.50"))
    increase_stock(
        organization=organization,
        product=product,
        warehouse=WarehouseFactory(organization=organization),
        quantity=Decimal("10"),
        movement_type=MovementType.ADJUSTMENT,
        user=UserFactory(),
    )
    return product


def _export(organization, report="inventory", **kwargs):
    return ReportExport.objects.create(
        organization=organization, report=report, requested_by=UserFactory(), **kwargs
    )


def test_request_export_returns_202_and_pending_record(
    org_client, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=False) as callbacks:
        response = org_client(Role.VIEWER).post(URL, {"report": "inventory"}, format="json")

    assert response.status_code == 202
    assert response.json()["status"] == "PENDING"
    assert response.json()["file_url"] is None
    assert len(callbacks) == 1  # the task is sent only after the commit


def test_task_generates_file_and_marks_done(organization, stocked):
    export = _export(organization)

    generate_export(export.pk)

    export.refresh_from_db()
    assert export.status == ExportStatus.DONE
    assert export.file.name.endswith(".xlsx")
    assert export.finished_at is not None
    assert Notification.objects.filter(recipient=export.requested_by, type="EXPORT_READY").exists()


def test_generated_workbook_contains_expected_rows(organization, stocked):
    export = _export(organization)

    generate_export(export.pk)

    export.refresh_from_db()
    workbook = load_workbook(BytesIO(export.file.read()))
    rows = list(workbook["Valuation"].iter_rows(values_only=True))
    assert rows[0] == ("SKU", "Product", "Quantity", "Unit cost", "Value")
    assert rows[1][0] == "BRG"
    assert rows[1][4] == 125.0


def test_task_failure_marks_failed(organization):
    export = _export(organization)

    with mock.patch("apps.reports.tasks.build_workbook", side_effect=RuntimeError("disk full")):
        with pytest.raises(RuntimeError):
            generate_export(export.pk)

    export.refresh_from_db()
    assert export.status == ExportStatus.FAILED
    assert "disk full" in export.error


def test_task_is_idempotent_for_done_export(organization, stocked):
    export = _export(organization)
    generate_export(export.pk)
    export.refresh_from_db()
    first_file = export.file.name

    with mock.patch("apps.reports.tasks.build_workbook") as build:
        generate_export(export.pk)

    build.assert_not_called()
    export.refresh_from_db()
    assert export.file.name == first_file


def test_full_flow_returns_file_url(org_client, stocked, django_capture_on_commit_callbacks):
    client = org_client(Role.MANAGER)
    with django_capture_on_commit_callbacks(execute=True):
        created = client.post(URL, {"report": "movements"}, format="json").json()

    body = client.get(f"{URL}{created['id']}/").json()

    assert body["status"] == "DONE"
    assert body["file_url"].startswith("http://testserver/media/exports/")


def test_export_of_other_organization_returns_404(org_client, other_organization):
    export = _export(other_organization)

    assert org_client(Role.OWNER).get(f"{URL}{export.pk}/").status_code == 404


def test_operator_cannot_export(org_client):
    assert (
        org_client(Role.OPERATOR).post(URL, {"report": "inventory"}, format="json").status_code
        == 403
    )


def test_unknown_report_rejected(org_client):
    response = org_client(Role.VIEWER).post(URL, {"report": "secrets"}, format="json")

    assert response.status_code == 400


@pytest.mark.parametrize(
    ("report", "first_sheet", "header"),
    [
        ("movements", "Movements", ("SKU", "Product", "In", "Out", "Net")),
        ("purchases", "Suppliers", ("Supplier", "Orders", "Value")),
        ("sales", "Customers", ("Customer", "Orders", "Value")),
    ],
)
def test_every_report_kind_can_be_exported(organization, stocked, report, first_sheet, header):
    export = _export(organization, report=report, filters={"date_from": "2020-01-01"})

    generate_export(export.pk)

    export.refresh_from_db()
    workbook = load_workbook(BytesIO(export.file.read()))
    assert workbook.sheetnames[0] == first_sheet
    assert next(workbook[first_sheet].iter_rows(values_only=True)) == header
