from io import StringIO

import pytest
from django.core.management import call_command
from django.db.models import Sum

from apps.inventory.models import InventoryBalance, StockMovement
from apps.organizations.models import Organization

pytestmark = pytest.mark.django_db


def test_seed_demo_creates_consistent_data():
    out = StringIO()

    call_command("seed_demo", "--products", "4", "--movements-per-product", "3", stdout=out)

    organization = Organization.objects.get(name="Demo Trading")
    assert StockMovement.objects.filter(organization=organization).count() == 12
    for balance in InventoryBalance.objects.filter(organization=organization):
        total = StockMovement.objects.filter(
            product=balance.product, warehouse=balance.warehouse
        ).aggregate(t=Sum("quantity"))["t"]
        assert total == balance.quantity
    assert "demo@example.com" in out.getvalue()
