from django.utils import timezone

from apps.notifications.models import Notification
from apps.organizations.models import Membership, Role

STOCK_ROLES = [Role.OWNER, Role.ADMIN, Role.MANAGER]


def stock_recipients(organization):
    """Users who are told about stock problems: active owners, admins and managers."""
    return [
        membership.user
        for membership in Membership.objects.filter(
            organization=organization, role__in=STOCK_ROLES, is_active=True
        ).select_related("user")
    ]


def notify(*, organization, recipients, type: str, params: dict) -> list[Notification]:
    return Notification.objects.bulk_create(
        [
            Notification(organization=organization, recipient=user, type=type, params=params)
            for user in recipients
        ]
    )


def mark_read(*, notification: Notification) -> Notification:
    if notification.read_at is None:
        notification.read_at = timezone.now()
        notification.save(update_fields=["read_at", "updated_at"])
    return notification


def mark_all_read(*, organization, user) -> int:
    return Notification.objects.filter(
        organization=organization, recipient=user, read_at__isnull=True
    ).update(read_at=timezone.now())
