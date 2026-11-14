from decimal import Decimal

import factory

from apps.accounts.tests.factories import UserFactory
from apps.inventory.models import InventoryBalance, MovementType, StockMovement
from apps.organizations.tests.factories import OrganizationFactory
from apps.products.tests.factories import ProductFactory
from apps.warehouses.tests.factories import WarehouseFactory

SAME_ORG = factory.SelfAttribute("..organization")


class InventoryBalanceFactory(factory.django.DjangoModelFactory):
    """For read tests only. Code under test must change stock through the service."""

    class Meta:
        model = InventoryBalance

    organization = factory.SubFactory(OrganizationFactory)
    product = factory.SubFactory(ProductFactory, organization=SAME_ORG)
    warehouse = factory.SubFactory(WarehouseFactory, organization=SAME_ORG)
    quantity = Decimal("0")


class StockMovementFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = StockMovement

    organization = factory.SubFactory(OrganizationFactory)
    product = factory.SubFactory(ProductFactory, organization=SAME_ORG)
    warehouse = factory.SubFactory(WarehouseFactory, organization=SAME_ORG)
    movement_type = MovementType.ADJUSTMENT
    quantity = Decimal("1")
    balance_after = Decimal("1")
    created_by = factory.SubFactory(UserFactory)
