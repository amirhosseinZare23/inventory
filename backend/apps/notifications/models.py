from django.conf import settings
from django.db import models

from common.models import OrganizationOwnedModel


class NotificationType(models.TextChoices):
    LOW_STOCK = "LOW_STOCK", "Low stock"
    LOW_STOCK_DIGEST = "LOW_STOCK_DIGEST", "Daily low-stock summary"
    EXPORT_READY = "EXPORT_READY", "Export ready"


class Notification(OrganizationOwnedModel):
    """A message for one user. Only `type` and `params` are stored; the frontend builds the
    sentence in the user's language."""

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    type = models.CharField(max_length=30, choices=NotificationType.choices)
    params = models.JSONField(default=dict, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(
                fields=["recipient", "organization", "read_at"], name="notification_inbox"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.type} for {self.recipient_id}"
