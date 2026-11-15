from decimal import Decimal
from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db.models import Sum

from apps.inventory.models import InventoryBalance, StockMovement
from apps.inventory.selectors import low_stock_products
from apps.organizations.models import Organization
from apps.purchases.models import PurchaseOrder
from apps.sales.models import SalesOrder
from apps.transfers.models import StockTransfer

pytestmark = pytest.mark.django_db


@pytest.fixture
def grocery():
    call_command("seed_grocery", stdout=StringIO())
    return Organization.objects.get(name="فروشگاه‌های زنجیره‌ای سبزینه")


def test_documents_reach_every_status(grocery):
    assert set(
        PurchaseOrder.objects.filter(organization=grocery).values_list("status", flat=True)
    ) == {
        "RECEIVED",
        "PARTIALLY_RECEIVED",
        "APPROVED",
        "SUBMITTED",
        "DRAFT",
    }
    assert set(
        SalesOrder.objects.filter(organization=grocery).values_list("status", flat=True)
    ) == {
        "DISPATCHED",
        "CONFIRMED",
        "DRAFT",
        "CANCELLED",
    }
    assert set(
        StockTransfer.objects.filter(organization=grocery).values_list("status", flat=True)
    ) == {
        "RECEIVED",
        "IN_TRANSIT",
        "DRAFT",
    }


def test_weighed_products_keep_decimal_quantities(grocery):
    tomatoes = InventoryBalance.objects.get(
        organization=grocery, product__sku="VEG-001", warehouse__code="WH-VNK"
    )
    # 30.500 transferred - 12.250 sold - 3.750 damaged
    assert tomatoes.quantity == Decimal("14.500")


def test_balances_match_movement_history(grocery):
    for balance in InventoryBalance.objects.filter(organization=grocery):
        total = StockMovement.objects.filter(
            product=balance.product, warehouse=balance.warehouse
        ).aggregate(t=Sum("quantity"))["t"]
        assert total == balance.quantity, balance


def test_some_products_are_low_on_stock(grocery):
    low = set(low_stock_products(grocery).values_list("sku", flat=True))

    assert {"FRU-003", "MEA-003", "SPC-002"} <= low


def test_running_twice_is_refused(grocery):
    with pytest.raises(CommandError):
        call_command("seed_grocery", stdout=StringIO())
