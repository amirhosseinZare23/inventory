from django.contrib import admin

from .models import Customer


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "phone", "organization", "is_active")
    list_filter = ("is_active", "organization")
    search_fields = ("name", "email", "phone")
