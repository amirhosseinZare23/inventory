from decimal import Decimal
from unittest import mock

import pytest

from apps.accounts.tests.factories import UserFactory
from apps.audit import actions
from apps.audit.models import AuditLog
from apps.audit.services import record
from apps.inventory.models import StockMovement
from apps.inventory.services import adjust_stock
from apps.organizations.models import Role
from apps.organizations.tests.factories import MembershipFactory
from apps.products.tests.factories import ProductFactory
from apps.purchases.models import PurchaseStatus
from apps.purchases.tests.factories import PurchaseOrderFactory
from apps.warehouses.tests.factories import WarehouseFactory
from common.exceptions import ImmutableRecordError

pytestmark = pytest.mark.django_db


def test_record_stores_actor_resource_and_changes(organization):
    product = ProductFactory(organization=organization)
    user = UserFactory()

    log = record(
        organization=organization,
        actor=user,
        action=actions.PRODUCT_UPDATED,
        resource=product,
        changes={"before": {"name": "a"}, "after": {"name": "b"}},
    )

    assert log.actor == user
    assert (log.resource_type, log.resource_id) == ("product", product.pk)
    assert log.changes["after"] == {"name": "b"}


def test_audit_log_is_immutable(organization):
    log = record(
        organization=organization,
        actor=UserFactory(),
        action=actions.PRODUCT_CREATED,
        resource=ProductFactory(organization=organization),
    )
    log.action = "CHANGED"

    with pytest.raises(ImmutableRecordError):
        log.save()
    with pytest.raises(ImmutableRecordError):
        log.delete()
    with pytest.raises(ImmutableRecordError):
        AuditLog.objects.all().update(action="X")


def test_stock_adjustment_writes_audit_with_before_and_after(organization):
    product = ProductFactory(organization=organization)
    warehouse = WarehouseFactory(organization=organization)
    user = UserFactory()
    adjust_stock(
        organization=organization,
        user=user,
        product=product,
        warehouse=warehouse,
        quantity=Decimal("100"),
        reason="INITIAL_STOCK",
    )

    adjust_stock(
        organization=organization,
        user=user,
        product=product,
        warehouse=warehouse,
        quantity=Decimal("-10"),
        reason="DAMAGE",
    )

    log = AuditLog.objects.filter(action=actions.STOCK_ADJUSTMENT).first()
    assert log.changes == {"before": {"quantity": "100.000"}, "after": {"quantity": "90.000"}}
    assert log.metadata["reason"] == "DAMAGE"


def test_purchase_approval_writes_audit(org_client, organization):
    order = PurchaseOrderFactory(organization=organization, status=PurchaseStatus.SUBMITTED)
    client = org_client(Role.MANAGER)

    client.post(f"/api/v1/purchases/{order.pk}/approve/", HTTP_USER_AGENT="pytest-agent")

    log = AuditLog.objects.get(action=actions.PURCHASE_APPROVED)
    assert log.actor == client.user
    assert log.changes == {"before": {"status": "SUBMITTED"}, "after": {"status": "APPROVED"}}
    assert log.metadata["user_agent"] == "pytest-agent"
    assert log.metadata["ip"]


def test_member_role_change_writes_audit(organization):
    owner = MembershipFactory(organization=organization, role=Role.OWNER)
    member = MembershipFactory(organization=organization, role=Role.VIEWER)
    from apps.organizations.services import change_member

    change_member(membership=member, actor=owner, role=Role.MANAGER)

    log = AuditLog.objects.get(action=actions.MEMBER_CHANGED)
    assert log.changes == {"before": {"role": "VIEWER"}, "after": {"role": "MANAGER"}}


def test_audit_is_rolled_back_when_operation_fails(organization):
    product = ProductFactory(organization=organization)
    warehouse = WarehouseFactory(organization=organization)

    with mock.patch.object(AuditLog.objects, "create", side_effect=RuntimeError("boom")):
        with pytest.raises(RuntimeError):
            adjust_stock(
                organization=organization,
                user=UserFactory(),
                product=product,
                warehouse=warehouse,
                quantity=Decimal("5"),
                reason="COUNT_CORRECTION",
            )

    # The audit row failed, so the stock change it describes was rolled back as well.
    assert not StockMovement.objects.exists()


def test_product_update_records_only_changed_fields(org_client, organization):
    product = ProductFactory(organization=organization, name="Old", selling_price=Decimal("5"))
    client = org_client(Role.MANAGER)

    client.patch(f"/api/v1/products/{product.pk}/", {"name": "New", "selling_price": "5.00"})

    log = AuditLog.objects.get(action=actions.PRODUCT_UPDATED)
    assert log.changes == {"before": {"name": "Old"}, "after": {"name": "New"}}


def test_product_create_and_deactivate_are_audited(org_client, organization):
    client = org_client(Role.MANAGER)
    unit = ProductFactory(organization=organization).unit

    product_id = client.post(
        "/api/v1/products/", {"name": "X", "sku": "X-1", "unit": unit.pk}
    ).json()["id"]
    client.delete(f"/api/v1/products/{product_id}/")

    assert list(
        AuditLog.objects.filter(resource_id=product_id)
        .order_by("id")
        .values_list("action", flat=True)
    ) == [actions.PRODUCT_CREATED, actions.PRODUCT_DEACTIVATED]
