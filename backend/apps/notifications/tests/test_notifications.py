from decimal import Decimal

import pytest

from apps.accounts.tests.factories import UserFactory
from apps.inventory.models import MovementType
from apps.inventory.services import decrease_stock, increase_stock
from apps.notifications.models import Notification, NotificationType
from apps.notifications.tasks import send_low_stock_digest
from apps.organizations.models import Role
from apps.organizations.tests.factories import MembershipFactory
from apps.products.tests.factories import ProductFactory
from apps.warehouses.tests.factories import WarehouseFactory

pytestmark = pytest.mark.django_db

URL = "/api/v1/notifications/"
D = Decimal


@pytest.fixture
def setup(organization):
    product = ProductFactory(organization=organization, sku="BRG", minimum_stock=D("20"))
    warehouse = WarehouseFactory(organization=organization)
    manager = MembershipFactory(organization=organization, role=Role.MANAGER).user
    operator = MembershipFactory(organization=organization, role=Role.OPERATOR).user
    increase_stock(
        organization=organization,
        product=product,
        warehouse=warehouse,
        quantity=D("25"),
        movement_type=MovementType.ADJUSTMENT,
        user=UserFactory(),
    )
    return {
        "organization": organization,
        "product": product,
        "warehouse": warehouse,
        "manager": manager,
        "operator": operator,
    }


def _decrease(setup, quantity):
    decrease_stock(
        organization=setup["organization"],
        product=setup["product"],
        warehouse=setup["warehouse"],
        quantity=D(quantity),
        movement_type=MovementType.SALE_DISPATCH,
        user=UserFactory(),
    )


def test_crossing_minimum_creates_notifications_for_managers_and_above(
    setup, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        _decrease(setup, "10")  # 25 -> 15, below the minimum of 20

    assert len(callbacks) == 1
    recipients = set(Notification.objects.values_list("recipient", flat=True))
    assert setup["manager"].pk in recipients
    assert setup["operator"].pk not in recipients
    notification = Notification.objects.get(recipient=setup["manager"])
    assert notification.type == NotificationType.LOW_STOCK
    assert notification.params["total"] == "15.000"
    assert notification.params["minimum"] == "20.000"


def test_no_notification_when_already_below_minimum(setup, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        _decrease(setup, "10")  # crosses: one notification per recipient
    first = Notification.objects.count()

    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        _decrease(setup, "1")  # still below: nothing new

    assert callbacks == []
    assert Notification.objects.count() == first


def test_no_notification_when_staying_above_minimum(setup, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        _decrease(setup, "5")  # 25 -> 20, not below

    assert callbacks == []


def test_no_notification_when_transaction_rolls_back(setup, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=False) as callbacks:
        with pytest.raises(Exception):  # noqa: B017, PT011
            from django.db import transaction

            with transaction.atomic():
                _decrease(setup, "10")
                raise RuntimeError("rollback")

    # The callback registered inside the rolled-back block is discarded.
    assert callbacks == []
    assert not Notification.objects.exists()


def test_user_sees_only_own_notifications(org_client, organization):
    client = org_client(Role.VIEWER)
    other = MembershipFactory(organization=organization).user
    Notification.objects.create(organization=organization, recipient=client.user, type="LOW_STOCK")
    Notification.objects.create(organization=organization, recipient=other, type="LOW_STOCK")

    assert client.get(URL).json()["count"] == 1


def test_mark_as_read_and_unread_count(org_client, organization):
    client = org_client(Role.VIEWER)
    notification = Notification.objects.create(
        organization=organization, recipient=client.user, type="LOW_STOCK"
    )
    assert client.get(f"{URL}unread-count/").json() == {"count": 1}

    response = client.post(f"{URL}{notification.pk}/read/")

    assert response.status_code == 200
    assert response.json()["read_at"] is not None
    assert client.get(f"{URL}unread-count/").json() == {"count": 0}


def test_read_all(org_client, organization):
    client = org_client(Role.VIEWER)
    for _ in range(3):
        Notification.objects.create(
            organization=organization, recipient=client.user, type="LOW_STOCK"
        )

    assert client.post(f"{URL}read-all/").status_code == 204
    assert client.get(URL, {"unread": "true"}).json()["count"] == 0


def test_cannot_read_someone_elses_notification(org_client, organization):
    other = MembershipFactory(organization=organization).user
    notification = Notification.objects.create(
        organization=organization, recipient=other, type="LOW_STOCK"
    )

    assert org_client(Role.OWNER).post(f"{URL}{notification.pk}/read/").status_code == 404


def test_daily_digest_notifies_organizations_with_low_stock(setup):
    _decrease(setup, "10")
    Notification.objects.all().delete()

    assert send_low_stock_digest() == 1
    digest = Notification.objects.get(recipient=setup["manager"])
    assert digest.type == NotificationType.LOW_STOCK_DIGEST
    assert digest.params == {"count": 1}
