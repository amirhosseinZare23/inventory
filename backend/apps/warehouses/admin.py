from django.contrib import admin

from .models import Warehouse


@admin.register(Warehouse)
class WarehouseAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "organization", "manager", "is_active")
    list_filter = ("is_active", "organization")
    search_fields = ("code", "name")
    list_select_related = ("organization", "manager")
