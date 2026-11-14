"""Stock data.

- `InventoryBalance` is the current quantity of one product in one warehouse. It exists so
  that "how much is in stock?" is one fast lookup, and so there is one row to lock while
  stock changes.
- `StockMovement` is the permanent history of every change. Movements are never updated
  or deleted; a mistake is corrected with a new, opposite movement.

Only `apps/inventory/services.py` may write these tables.
"""

from decimal import Decimal

from django.conf import settings
from django.db import models

from common.exceptions import ImmutableRecordError
from common.models import OrganizationOwnedModel


class InventoryBalance(OrganizationOwnedModel):
    product = models.ForeignKey(
        "products.Product", on_delete=models.PROTECT, related_name="balances"
    )
    warehouse = models.ForeignKey(
        "warehouses.Warehouse", on_delete=models.PROTECT, related_name="balances"
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal("0"))

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["product", "warehouse"], name="inventory_balance_unique_product_warehouse"
            ),
            # The last line of defence: even a bug in the service cannot store negative stock.
            models.CheckConstraint(
                condition=models.Q(quantity__gte=0), name="inventory_balance_quantity_gte_0"
            ),
        ]
        indexes = [models.Index(fields=["organization", "warehouse"])]

    def __str__(self) -> str:
        return f"{self.product_id}@{self.warehouse_id}: {self.quantity}"


class MovementType(models.TextChoices):
    INITIAL = "INITIAL", "Initial stock"
    ADJUSTMENT = "ADJUSTMENT", "Adjustment"
    PURCHASE_RECEIPT = "PURCHASE_RECEIPT", "Purchase receipt"
    SALE_DISPATCH = "SALE_DISPATCH", "Sale dispatch"
    TRANSFER_OUT = "TRANSFER_OUT", "Transfer out"
    TRANSFER_IN = "TRANSFER_IN", "Transfer in"
    TRANSFER_RETURN = "TRANSFER_RETURN", "Transfer return"


class AdjustmentReason(models.TextChoices):
    INITIAL_STOCK = "INITIAL_STOCK", "Initial stock"
    COUNT_CORRECTION = "COUNT_CORRECTION", "Count correction"
    DAMAGE = "DAMAGE", "Damage"
    LOSS = "LOSS", "Loss"
    OTHER = "OTHER", "Other"


class ImmutableQuerySet(models.QuerySet):
    """Blocks bulk changes, which would bypass the model's save() and delete() checks."""

    def update(self, **kwargs):
        raise ImmutableRecordError("Stock movements cannot be updated.")

    def delete(self):
        raise ImmutableRecordError("Stock movements cannot be deleted.")


class StockMovement(models.Model):
    organization = models.ForeignKey(
        "organizations.Organization", on_delete=models.PROTECT, related_name="+"
    )
    product = models.ForeignKey(
        "products.Product", on_delete=models.PROTECT, related_name="movements"
    )
    warehouse = models.ForeignKey(
        "warehouses.Warehouse", on_delete=models.PROTECT, related_name="movements"
    )
    movement_type = models.CharField(max_length=20, choices=MovementType.choices)
    quantity = models.DecimalField(
        max_digits=14,
        decimal_places=3,
        help_text="Signed: positive increases stock, negative decreases it.",
    )
    balance_after = models.DecimalField(max_digits=14, decimal_places=3)
    reason = models.CharField(max_length=30, blank=True, choices=AdjustmentReason.choices)
    note = models.TextField(blank=True)
    reference_type = models.CharField(max_length=30, blank=True)
    reference_id = models.BigIntegerField(null=True, blank=True)
    # NULL (not "") means "no key": the partial unique constraint below ignores NULL rows.
    idempotency_key = models.CharField(max_length=64, null=True, blank=True)  # noqa: DJ001
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    objects = ImmutableQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(quantity=0), name="inventory_movement_quantity_not_0"
            ),
            models.CheckConstraint(
                condition=models.Q(balance_after__gte=0),
                name="inventory_movement_balance_after_gte_0",
            ),
            models.UniqueConstraint(
                fields=["organization", "idempotency_key"],
                condition=models.Q(idempotency_key__isnull=False),
                name="inventory_movement_unique_idempotency_key",
            ),
        ]
        indexes = [
            models.Index(
                fields=["organization", "product", "warehouse", "-created_at"],
                name="inventory_movement_history",
            ),
            models.Index(fields=["reference_type", "reference_id"], name="inventory_movement_ref"),
        ]

    def __str__(self) -> str:
        return f"{self.movement_type} {self.quantity} of {self.product_id}@{self.warehouse_id}"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ImmutableRecordError("Stock movements cannot be updated.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ImmutableRecordError("Stock movements cannot be deleted.")
