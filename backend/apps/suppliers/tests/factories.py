import factory

from apps.organizations.tests.factories import OrganizationFactory
from apps.suppliers.models import Supplier


class SupplierFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Supplier

    organization = factory.SubFactory(OrganizationFactory)
    name = factory.Sequence(lambda n: f"Supplier {n}")
    email = factory.Sequence(lambda n: f"supplier{n}@example.com")
    phone = factory.Sequence(lambda n: f"+49 30 {n:07d}")
