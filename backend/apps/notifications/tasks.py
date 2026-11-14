from celery import shared_task

from apps.inventory.selectors import inventory_summary, low_stock_products
from apps.notifications.models import NotificationType
from apps.notifications.services import notify, stock_recipients
from apps.organizations.models import Organization


@shared_task
def send_low_stock_notification(product_id: int) -> bool:
    """Notify managers that a product went below its minimum stock.

    The total is computed again here: stock may have been refilled between the change and
    the moment the worker runs this task.
    """
    product = inventory_summary().filter(pk=product_id).select_related("organization").first()
    if product is None or not product.is_active or product.minimum_stock <= 0:
        return False
    if product.total_quantity >= product.minimum_stock:
        return False
    notify(
        organization=product.organization,
        recipients=stock_recipients(product.organization),
        type=NotificationType.LOW_STOCK,
        params={
            "product_id": product.pk,
            "sku": product.sku,
            "name": product.name,
            "total": str(product.total_quantity),
            "minimum": str(product.minimum_stock),
        },
    )
    return True


@shared_task
def send_low_stock_digest() -> int:
    """Daily: one summary per organization that still has products below their minimum."""
    sent = 0
    for organization in Organization.objects.filter(is_active=True):
        count = low_stock_products(organization).count()
        if count:
            notify(
                organization=organization,
                recipients=stock_recipients(organization),
                type=NotificationType.LOW_STOCK_DIGEST,
                params={"count": count},
            )
            sent += 1
    return sent
