import pytest

from apps.inventory.models import StockMovement
from apps.organizations.models import Role
from apps.purchases.models import PurchaseStatus
from apps.purchases.tests.factories import PurchaseOrderFactory, PurchaseOrderItemFactory

pytestmark = pytest.mark.django_db

URL = "/api/v1/purchases/"
ALL_STATUSES = [s.value for s in PurchaseStatus]
ALLOWED = {
    "submit": {"DRAFT"},
    "approve": {"SUBMITTED"},
    "reject": {"SUBMITTED"},
    "cancel": {"DRAFT", "SUBMITTED", "APPROVED"},
}
TARGET = {"submit": "SUBMITTED", "approve": "APPROVED", "reject": "REJECTED", "cancel": "CANCELLED"}


def _act(client, order, action):
    return client.post(f"{URL}{order.pk}/{action}/")


def test_submit_moves_draft_to_submitted(org_client, organization):
    order = PurchaseOrderFactory(organization=organization)

    response = _act(org_client(Role.OPERATOR), order, "submit")

    assert response.status_code == 200
    assert response.json()["status"] == "SUBMITTED"


def test_approve_sets_approver_and_time(org_client, organization):
    order = PurchaseOrderFactory(organization=organization, status=PurchaseStatus.SUBMITTED)
    client = org_client(Role.MANAGER)

    body = _act(client, order, "approve").json()

    assert body["status"] == "APPROVED"
    assert body["approved_by"] == client.user.pk
    assert body["approved_at"] is not None


@pytest.mark.parametrize(("action", "start"), [(a, s) for a in ALLOWED for s in sorted(ALLOWED[a])])
def test_allowed_transitions(org_client, organization, action, start):
    order = PurchaseOrderFactory(organization=organization, status=start)

    response = _act(org_client(Role.OWNER), order, action)

    assert response.status_code == 200
    assert response.json()["status"] == TARGET[action]


@pytest.mark.parametrize(
    ("action", "start"),
    [(a, s) for a in ALLOWED for s in ALL_STATUSES if s not in ALLOWED[a]],
)
def test_invalid_transitions_return_409(org_client, organization, action, start):
    order = PurchaseOrderFactory(organization=organization, status=start)

    response = _act(org_client(Role.OWNER), order, action)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "invalid_state"
    order.refresh_from_db()
    assert order.status == start


def test_cancel_after_partial_receive_returns_409(org_client, organization):
    order = PurchaseOrderFactory(
        organization=organization, status=PurchaseStatus.PARTIALLY_RECEIVED
    )

    assert _act(org_client(Role.OWNER), order, "cancel").status_code == 409


def test_operator_cannot_approve(org_client, organization):
    order = PurchaseOrderFactory(organization=organization, status=PurchaseStatus.SUBMITTED)

    assert _act(org_client(Role.OPERATOR), order, "approve").status_code == 403


def test_viewer_cannot_submit(org_client, organization):
    order = PurchaseOrderFactory(organization=organization)

    assert _act(org_client(Role.VIEWER), order, "submit").status_code == 403


def test_actions_do_not_change_stock(org_client, organization):
    """Required scenario 4 (part 2): approval must not increase stock."""
    order = PurchaseOrderFactory(organization=organization)
    PurchaseOrderItemFactory(order=order)
    client = org_client(Role.OWNER)

    _act(client, order, "submit")
    _act(client, order, "approve")

    assert not StockMovement.objects.exists()
