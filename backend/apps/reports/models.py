from django.conf import settings
from django.db import models

from common.models import OrganizationOwnedModel


class ReportKind(models.TextChoices):
    INVENTORY = "inventory", "Inventory valuation"
    MOVEMENTS = "movements", "Stock movements"
    PURCHASES = "purchases", "Purchases"
    SALES = "sales", "Sales"


class ExportStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    RUNNING = "RUNNING", "Running"
    DONE = "DONE", "Done"
    FAILED = "FAILED", "Failed"


class ReportExport(OrganizationOwnedModel):
    """An Excel file of a report, built in the background by a Celery worker."""

    report = models.CharField(max_length=30, choices=ReportKind.choices)
    filters = models.JSONField(default=dict, blank=True)
    status = models.CharField(
        max_length=20, choices=ExportStatus.choices, default=ExportStatus.PENDING
    )
    file = models.FileField(upload_to="exports/%Y/%m/", blank=True)
    error = models.TextField(blank=True)
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self) -> str:
        return f"{self.report} export {self.pk} ({self.status})"
