from django.contrib import admin

from .models import InventoryBalance, StockMovement


class ReadOnlyAdmin(admin.ModelAdmin):
    """Stock is changed only by the inventory service, never by hand in the admin."""

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(InventoryBalance)
class InventoryBalanceAdmin(ReadOnlyAdmin):
    list_display = ("product", "warehouse", "quantity", "organization", "updated_at")
    list_filter = ("organization", "warehouse")
    search_fields = ("product__sku", "product__name")
    list_select_related = ("product", "warehouse", "organization")


@admin.register(StockMovement)
class StockMovementAdmin(ReadOnlyAdmin):
    list_display = (
        "created_at",
        "movement_type",
        "product",
        "warehouse",
        "quantity",
        "balance_after",
        "created_by",
    )
    list_filter = ("movement_type", "organization", "warehouse")
    search_fields = ("product__sku", "product__name", "note")
    list_select_related = ("product", "warehouse", "created_by")
