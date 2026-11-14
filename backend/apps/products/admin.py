from django.contrib import admin

from .models import Category, Unit


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "parent", "organization", "is_active")
    list_filter = ("is_active", "organization")
    search_fields = ("name",)


@admin.register(Unit)
class UnitAdmin(admin.ModelAdmin):
    list_display = ("name", "symbol", "organization")
    list_filter = ("organization",)
    search_fields = ("name", "symbol")
