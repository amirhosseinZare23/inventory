from decimal import Decimal

import factory

from apps.organizations.tests.factories import OrganizationFactory
from apps.products.models import Category, Product, Unit


class CategoryFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Category

    organization = factory.SubFactory(OrganizationFactory)
    name = factory.Sequence(lambda n: f"Category {n}")


class UnitFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Unit

    organization = factory.SubFactory(OrganizationFactory)
    name = factory.Sequence(lambda n: f"unit-{n}")
    symbol = factory.Sequence(lambda n: f"u{n}")


class ProductFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Product

    organization = factory.SubFactory(OrganizationFactory)
    name = factory.Sequence(lambda n: f"Product {n}")
    sku = factory.Sequence(lambda n: f"SKU-{n:04d}")
    unit = factory.SubFactory(UnitFactory, organization=factory.SelfAttribute("..organization"))
    purchase_price = Decimal("10.00")
    selling_price = Decimal("15.00")
