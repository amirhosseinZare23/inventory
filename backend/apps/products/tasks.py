from celery import shared_task
from django.db import transaction
from django.utils import timezone

from apps.audit import actions as audit_actions
from apps.audit.services import record
from apps.products.importer import import_products
from apps.products.models import ImportStatus, ProductImport


@shared_task
def process_product_import(import_id: int) -> str:
    product_import = ProductImport.objects.select_related("organization").get(pk=import_id)
    if product_import.status in (ImportStatus.DONE, ImportStatus.FAILED):
        return product_import.status
    product_import.status = ImportStatus.RUNNING
    product_import.save(update_fields=["status", "updated_at"])
    try:
        with transaction.atomic():
            product_import.file.open("rb")
            content = product_import.file.read()
            product_import.file.close()
            total, created, errors = import_products(
                organization=product_import.organization, content=content
            )
            product_import.total_rows = total
            product_import.created_count = created
            product_import.errors = errors
            product_import.status = ImportStatus.DONE
            product_import.finished_at = timezone.now()
            product_import.save()
            record(
                organization=product_import.organization,
                actor=product_import.requested_by,
                action=audit_actions.PRODUCTS_IMPORTED,
                resource=product_import,
                metadata={"total_rows": total, "created": created, "errors": len(errors)},
            )
    except Exception:
        ProductImport.objects.filter(pk=import_id).update(
            status=ImportStatus.FAILED, finished_at=timezone.now()
        )
        raise
    return product_import.status
