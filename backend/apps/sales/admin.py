from django.contrib import admin

from .models import SalesOrder, SalesOrderItem, SalesStatus


class SalesOrderItemInline(admin.TabularInline):
    model = SalesOrderItem
    extra = 0

    def has_change_permission(self, request, obj=None):
        return obj is None or obj.status == SalesStatus.DRAFT

    has_add_permission = has_change_permission
    has_delete_permission = has_change_permission


@admin.register(SalesOrder)
class SalesOrderAdmin(admin.ModelAdmin):
    list_display = ("number", "customer", "warehouse", "status", "organization", "created_at")
    list_filter = ("status", "organization")
    search_fields = ("number", "customer__name")
    readonly_fields = (
        "number",
        "status",
        "created_by",
        "confirmed_by",
        "confirmed_at",
        "dispatched_by",
        "dispatched_at",
    )
    list_select_related = ("customer", "warehouse", "organization")
    inlines = [SalesOrderItemInline]
