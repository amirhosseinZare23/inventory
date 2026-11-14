import datetime

from celery import shared_task
from django.core.files.base import ContentFile
from django.utils import timezone

from apps.notifications.models import NotificationType
from apps.notifications.services import notify
from apps.reports.excel import build_workbook
from apps.reports.models import ExportStatus, ReportExport
from apps.warehouses.models import Warehouse


def _parse_filters(export: ReportExport) -> dict:
    """Stored filters are JSON (strings and IDs); the selectors expect dates and objects."""
    filters = export.filters or {}
    parsed = {}
    for name in ("date_from", "date_to"):
        if filters.get(name):
            parsed[name] = datetime.date.fromisoformat(filters[name])
    if filters.get("warehouse"):
        parsed["warehouse"] = Warehouse.objects.get(
            pk=filters["warehouse"], organization=export.organization
        )
    if export.report == "inventory":
        parsed.pop("date_from", None)
        parsed.pop("date_to", None)
    return parsed


@shared_task
def generate_export(export_id: int) -> str:
    """Build the Excel file. Safe to run twice: a finished export is not rebuilt."""
    export = ReportExport.objects.select_related("organization").get(pk=export_id)
    if export.status == ExportStatus.DONE:
        return export.status
    export.status = ExportStatus.RUNNING
    export.save(update_fields=["status", "updated_at"])
    try:
        content = build_workbook(
            organization=export.organization, report=export.report, filters=_parse_filters(export)
        )
        stamp = timezone.now().strftime("%Y%m%d-%H%M%S")
        export.file.save(f"{export.report}-{stamp}.xlsx", ContentFile(content), save=False)
        export.status = ExportStatus.DONE
        export.finished_at = timezone.now()
        export.save(update_fields=["file", "status", "finished_at", "updated_at"])
    except Exception as exc:
        export.status = ExportStatus.FAILED
        export.error = str(exc)[:1000]
        export.finished_at = timezone.now()
        export.save(update_fields=["status", "error", "finished_at", "updated_at"])
        raise
    notify(
        organization=export.organization,
        recipients=[export.requested_by],
        type=NotificationType.EXPORT_READY,
        params={"export_id": export.pk, "report": export.report},
    )
    return export.status
