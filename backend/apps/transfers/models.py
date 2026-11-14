from django.conf import settings
from django.db import models

from common.models import OrganizationOwnedModel


class TransferStatus(models.TextChoices):
    DRAFT = "DRAFT", "Draft"
    IN_TRANSIT = "IN_TRANSIT", "In transit"
    RECEIVED = "RECEIVED", "Received"
    CANCELLED = "CANCELLED", "Cancelled"


class StockTransfer(OrganizationOwnedModel):
    """Moves stock between two warehouses of the same organization in two steps.

    While IN_TRANSIT the goods are in neither warehouse: shipping removed them from the
    source and receiving adds them to the destination.
    """

    number = models.CharField(max_length=20)
    source = models.ForeignKey(
        "warehouses.Warehouse", on_delete=models.PROTECT, related_name="outgoing_transfers"
    )
    destination = models.ForeignKey(
        "warehouses.Warehouse", on_delete=models.PROTECT, related_name="incoming_transfers"
    )
    status = models.CharField(
        max_length=20, choices=TransferStatus.choices, default=TransferStatus.DRAFT
    )
    note = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    shipped_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    shipped_at = models.DateTimeField(null=True, blank=True)
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    received_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "number"], name="transfers_transfer_unique_org_number"
            ),
            models.CheckConstraint(
                condition=~models.Q(source=models.F("destination")),
                name="transfers_transfer_source_not_destination",
            ),
        ]
        indexes = [models.Index(fields=["organization", "status"])]

    def __str__(self) -> str:
        return self.number


class StockTransferItem(models.Model):
    transfer = models.ForeignKey(StockTransfer, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(
        "products.Product", on_delete=models.PROTECT, related_name="transfer_items"
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=3)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["transfer", "product"], name="transfers_item_unique_transfer_product"
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0), name="transfers_item_quantity_gt_0"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.transfer_id}: {self.product_id} x {self.quantity}"
