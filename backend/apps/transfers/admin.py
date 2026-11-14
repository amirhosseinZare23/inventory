from django.contrib import admin

from .models import StockTransfer, StockTransferItem, TransferStatus


class StockTransferItemInline(admin.TabularInline):
    model = StockTransferItem
    extra = 0

    def has_change_permission(self, request, obj=None):
        return obj is None or obj.status == TransferStatus.DRAFT

    has_add_permission = has_change_permission
    has_delete_permission = has_change_permission


@admin.register(StockTransfer)
class StockTransferAdmin(admin.ModelAdmin):
    list_display = ("number", "source", "destination", "status", "organization", "created_at")
    list_filter = ("status", "organization")
    search_fields = ("number",)
    readonly_fields = (
        "number",
        "status",
        "created_by",
        "shipped_by",
        "shipped_at",
        "received_by",
        "received_at",
    )
    list_select_related = ("source", "destination", "organization")
    inlines = [StockTransferItemInline]
