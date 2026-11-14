import factory

from apps.organizations.tests.factories import OrganizationFactory
from apps.products.models import Category, Unit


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
