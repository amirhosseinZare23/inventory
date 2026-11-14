from decimal import Decimal

from django.conf import settings
from django.db import models

from common.models import OrganizationOwnedModel


class PurchaseStatus(models.TextChoices):
    DRAFT = "DRAFT", "Draft"
    SUBMITTED = "SUBMITTED", "Submitted"
    APPROVED = "APPROVED", "Approved"
    PARTIALLY_RECEIVED = "PARTIALLY_RECEIVED", "Partially received"
    RECEIVED = "RECEIVED", "Received"
    REJECTED = "REJECTED", "Rejected"
    CANCELLED = "CANCELLED", "Cancelled"


class PurchaseOrder(OrganizationOwnedModel):
    number = models.CharField(max_length=20)
    supplier = models.ForeignKey(
        "suppliers.Supplier", on_delete=models.PROTECT, related_name="purchase_orders"
    )
    warehouse = models.ForeignKey(
        "warehouses.Warehouse",
        on_delete=models.PROTECT,
        related_name="purchase_orders",
        help_text="Where the goods will be received.",
    )
    status = models.CharField(
        max_length=20, choices=PurchaseStatus.choices, default=PurchaseStatus.DRAFT
    )
    note = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "number"], name="purchases_order_unique_org_number"
            ),
        ]
        indexes = [models.Index(fields=["organization", "status"])]

    def __str__(self) -> str:
        return self.number


class PurchaseOrderItem(models.Model):
    order = models.ForeignKey(PurchaseOrder, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(
        "products.Product", on_delete=models.PROTECT, related_name="purchase_items"
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=3)
    received_quantity = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal("0"))
    unit_price = models.DecimalField(
        max_digits=14, decimal_places=2, help_text="Price at the time of ordering."
    )

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["order", "product"], name="purchases_item_unique_order_product"
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0), name="purchases_item_quantity_gt_0"
            ),
            models.CheckConstraint(
                condition=models.Q(unit_price__gte=0), name="purchases_item_unit_price_gte_0"
            ),
            models.CheckConstraint(
                condition=models.Q(received_quantity__gte=0)
                & models.Q(received_quantity__lte=models.F("quantity")),
                name="purchases_item_received_within_ordered",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.order_id}: {self.product_id} x {self.quantity}"

    @property
    def outstanding_quantity(self) -> Decimal:
        return self.quantity - self.received_quantity


class PurchaseReceipt(OrganizationOwnedModel):
    """One receiving event. Its stock movements point to it with
    reference_type="purchase_receipt" and reference_id=<receipt id>."""

    order = models.ForeignKey(PurchaseOrder, on_delete=models.PROTECT, related_name="receipts")
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    # NULL (not "") means "no key": the partial unique constraint ignores NULL rows.
    idempotency_key = models.CharField(max_length=64, null=True, blank=True)  # noqa: DJ001
    note = models.TextField(blank=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "idempotency_key"],
                condition=models.Q(idempotency_key__isnull=False),
                name="purchases_receipt_unique_idempotency_key",
            ),
        ]

    def __str__(self) -> str:
        return f"Receipt {self.pk} of {self.order_id}"
