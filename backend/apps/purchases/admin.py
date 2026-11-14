from django.contrib import admin

from .models import PurchaseOrder, PurchaseOrderItem, PurchaseReceipt, PurchaseStatus


class PurchaseOrderItemInline(admin.TabularInline):
    model = PurchaseOrderItem
    extra = 0
    readonly_fields = ("received_quantity",)

    def has_change_permission(self, request, obj=None):
        # Lines may be edited only while the order is a draft.
        return obj is None or obj.status == PurchaseStatus.DRAFT

    has_add_permission = has_change_permission
    has_delete_permission = has_change_permission


@admin.register(PurchaseOrder)
class PurchaseOrderAdmin(admin.ModelAdmin):
    list_display = ("number", "supplier", "warehouse", "status", "organization", "created_at")
    list_filter = ("status", "organization")
    search_fields = ("number", "supplier__name")
    readonly_fields = ("number", "status", "approved_by", "approved_at", "created_by")
    list_select_related = ("supplier", "warehouse", "organization")
    inlines = [PurchaseOrderItemInline]


@admin.register(PurchaseReceipt)
class PurchaseReceiptAdmin(admin.ModelAdmin):
    list_display = ("id", "order", "received_by", "created_at")
    list_select_related = ("order", "received_by")

    def has_change_permission(self, request, obj=None):
        return False
