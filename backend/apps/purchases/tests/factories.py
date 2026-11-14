from decimal import Decimal

import factory

from apps.accounts.tests.factories import UserFactory
from apps.organizations.tests.factories import OrganizationFactory
from apps.products.tests.factories import ProductFactory
from apps.purchases.models import PurchaseOrder, PurchaseOrderItem, PurchaseStatus
from apps.suppliers.tests.factories import SupplierFactory
from apps.warehouses.tests.factories import WarehouseFactory

SAME_ORG = factory.SelfAttribute("..organization")


class PurchaseOrderFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PurchaseOrder

    organization = factory.SubFactory(OrganizationFactory)
    number = factory.Sequence(lambda n: f"PO-{n:06d}")
    supplier = factory.SubFactory(SupplierFactory, organization=SAME_ORG)
    warehouse = factory.SubFactory(WarehouseFactory, organization=SAME_ORG)
    status = PurchaseStatus.DRAFT
    created_by = factory.SubFactory(UserFactory)


class PurchaseOrderItemFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PurchaseOrderItem

    order = factory.SubFactory(PurchaseOrderFactory)
    product = factory.SubFactory(
        ProductFactory, organization=factory.SelfAttribute("..order.organization")
    )
    quantity = Decimal("10")
    unit_price = Decimal("12.50")
