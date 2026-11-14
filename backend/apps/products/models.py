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
