from decimal import Decimal

import factory

from apps.accounts.tests.factories import UserFactory
from apps.customers.tests.factories import CustomerFactory
from apps.organizations.tests.factories import OrganizationFactory
from apps.products.tests.factories import ProductFactory
from apps.sales.models import SalesOrder, SalesOrderItem, SalesStatus
from apps.warehouses.tests.factories import WarehouseFactory

SAME_ORG = factory.SelfAttribute("..organization")


class SalesOrderFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = SalesOrder

    organization = factory.SubFactory(OrganizationFactory)
    number = factory.Sequence(lambda n: f"SO-{n:06d}")
    customer = factory.SubFactory(CustomerFactory, organization=SAME_ORG)
    warehouse = factory.SubFactory(WarehouseFactory, organization=SAME_ORG)
    status = SalesStatus.DRAFT
    created_by = factory.SubFactory(UserFactory)


class SalesOrderItemFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = SalesOrderItem

    order = factory.SubFactory(SalesOrderFactory)
    product = factory.SubFactory(
        ProductFactory, organization=factory.SelfAttribute("..order.organization")
    )
    quantity = Decimal("10")
    unit_price = Decimal("18.00")
