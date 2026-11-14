from decimal import Decimal

import factory

from apps.accounts.tests.factories import UserFactory
from apps.organizations.tests.factories import OrganizationFactory
from apps.products.tests.factories import ProductFactory
from apps.transfers.models import StockTransfer, StockTransferItem, TransferStatus
from apps.warehouses.tests.factories import WarehouseFactory

SAME_ORG = factory.SelfAttribute("..organization")


class StockTransferFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = StockTransfer

    organization = factory.SubFactory(OrganizationFactory)
    number = factory.Sequence(lambda n: f"TR-{n:06d}")
    source = factory.SubFactory(WarehouseFactory, organization=SAME_ORG)
    destination = factory.SubFactory(WarehouseFactory, organization=SAME_ORG)
    status = TransferStatus.DRAFT
    created_by = factory.SubFactory(UserFactory)


class StockTransferItemFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = StockTransferItem

    transfer = factory.SubFactory(StockTransferFactory)
    product = factory.SubFactory(
        ProductFactory, organization=factory.SelfAttribute("..transfer.organization")
    )
    quantity = Decimal("10")
