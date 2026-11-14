from decimal import Decimal

import pytest
from django.db import IntegrityError

from apps.sales.tests.factories import SalesOrderFactory, SalesOrderItemFactory

pytestmark = pytest.mark.django_db


def test_item_quantity_must_be_positive():
    with pytest.raises(IntegrityError):
        SalesOrderItemFactory(quantity=Decimal("0"))


def test_unit_price_cannot_be_negative():
    with pytest.raises(IntegrityError):
        SalesOrderItemFactory(unit_price=Decimal("-1"))


def test_product_unique_per_order():
    item = SalesOrderItemFactory()

    with pytest.raises(IntegrityError):
        SalesOrderItemFactory(order=item.order, product=item.product)


def test_number_unique_per_organization():
    order = SalesOrderFactory()

    with pytest.raises(IntegrityError):
        SalesOrderFactory(organization=order.organization, number=order.number)
