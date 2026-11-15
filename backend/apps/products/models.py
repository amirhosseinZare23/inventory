from decimal import Decimal

from django.db import models

from common.models import OrganizationOwnedModel


class Category(OrganizationOwnedModel):
    name = models.CharField(max_length=150)
    parent = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="children"
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "categories"
        constraints = [
            # nulls_distinct=False: two root categories (parent is NULL) with the same name
            # are duplicates too. Without it PostgreSQL treats every NULL as different.
            models.UniqueConstraint(
                fields=["organization", "parent", "name"],
                name="products_category_unique_org_parent_name",
                nulls_distinct=False,
            ),
            models.CheckConstraint(
                condition=~models.Q(parent=models.F("id")),
                name="products_category_not_own_parent",
            ),
        ]

    def __str__(self) -> str:
        return self.name


class Unit(OrganizationOwnedModel):
    name = models.CharField(max_length=50)
    symbol = models.CharField(max_length=10)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "name"], name="products_unit_unique_org_name"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.symbol})"


class Product(OrganizationOwnedModel):
    name = models.CharField(max_length=200)
    sku = models.CharField(max_length=50, help_text="Stock keeping unit, unique per organization.")
    barcode = models.CharField(max_length=64, blank=True)
    description = models.TextField(blank=True)
    category = models.ForeignKey(
        Category, null=True, blank=True, on_delete=models.PROTECT, related_name="products"
    )
    unit = models.ForeignKey(Unit, on_delete=models.PROTECT, related_name="products")
    purchase_price = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0"))
    selling_price = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0"))
    minimum_stock = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal("0"))
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "sku"], name="products_product_unique_org_sku"
            ),
            # Many products may have no barcode; only non-empty barcodes must be unique.
            models.UniqueConstraint(
                fields=["organization", "barcode"],
                condition=~models.Q(barcode=""),
                name="products_product_unique_org_barcode",
            ),
            models.CheckConstraint(
                condition=models.Q(purchase_price__gte=0),
                name="products_product_purchase_price_gte_0",
            ),
            models.CheckConstraint(
                condition=models.Q(selling_price__gte=0),
                name="products_product_selling_price_gte_0",
            ),
            models.CheckConstraint(
                condition=models.Q(minimum_stock__gte=0),
                name="products_product_minimum_stock_gte_0",
            ),
        ]
        indexes = [
            models.Index(fields=["organization", "name"]),
            models.Index(fields=["organization", "is_active"]),
        ]

    def __str__(self) -> str:
        return f"{self.sku} {self.name}"


class ImportStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    RUNNING = "RUNNING", "Running"
    DONE = "DONE", "Done"
    FAILED = "FAILED", "Failed"


class ProductImport(OrganizationOwnedModel):
    """A CSV file of products, processed in the background."""

    file = models.FileField(upload_to="imports/%Y/%m/")
    status = models.CharField(
        max_length=20, choices=ImportStatus.choices, default=ImportStatus.PENDING
    )
    total_rows = models.PositiveIntegerField(default=0)
    created_count = models.PositiveIntegerField(default=0)
    errors = models.JSONField(default=list, blank=True)
    requested_by = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self) -> str:
        return f"Product import {self.pk} ({self.status})"
