from django.contrib import admin

from .models import Supplier


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "phone", "organization", "is_active")
    list_filter = ("is_active", "organization")
    search_fields = ("name", "email", "phone")
