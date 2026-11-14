from django.contrib import admin

from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("created_at", "type", "recipient", "organization", "read_at")
    list_filter = ("type", "organization")
    list_select_related = ("recipient", "organization")
