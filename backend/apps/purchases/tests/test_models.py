import threading
from decimal import Decimal

import pytest
from django.db import IntegrityError, connections, transaction

from apps.organizations.services import next_number
from apps.organizations.tests.factories import OrganizationFactory
from apps.purchases.tests.factories import PurchaseOrderFactory, PurchaseOrderItemFactory

pytestmark = pytest.mark.django_db


def test_next_number_increments_per_organization_and_key():
    first, second = OrganizationFactory(), OrganizationFactory()

    with transaction.atomic():
        numbers = [
            next_number(organization=first, key="PO"),
            next_number(organization=first, key="PO"),
            next_number(organization=first, key="SO"),
            next_number(organization=second, key="PO"),
        ]

    assert numbers == ["PO-000001", "PO-000002", "SO-000001", "PO-000001"]


@pytest.mark.django_db(transaction=True)
def test_next_number_requires_transaction():
    # transaction=True: normal tests already run inside a transaction, which would hide this.
    with pytest.raises(RuntimeError):
        next_number(organization=OrganizationFactory(), key="PO")


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_next_number_is_unique_under_concurrency():
    organization = OrganizationFactory()
    barrier = threading.Barrier(8)
    numbers = []
    lock = threading.Lock()

    def take():
        try:
            barrier.wait()
            with transaction.atomic():
                number = next_number(organization=organization, key="PO")
            with lock:
                numbers.append(number)
        finally:
            connections.close_all()

    threads = [threading.Thread(target=take) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(numbers) == [f"PO-{i:06d}" for i in range(1, 9)]


def test_item_quantity_must_be_positive():
    with pytest.raises(IntegrityError):
        PurchaseOrderItemFactory(quantity=Decimal("0"))


def test_received_quantity_cannot_exceed_ordered():
    with pytest.raises(IntegrityError):
        PurchaseOrderItemFactory(quantity=Decimal("10"), received_quantity=Decimal("11"))


def test_product_unique_per_order():
    item = PurchaseOrderItemFactory()

    with pytest.raises(IntegrityError):
        PurchaseOrderItemFactory(order=item.order, product=item.product)


def test_number_unique_per_organization():
    order = PurchaseOrderFactory()

    with pytest.raises(IntegrityError):
        PurchaseOrderFactory(organization=order.organization, number=order.number)
