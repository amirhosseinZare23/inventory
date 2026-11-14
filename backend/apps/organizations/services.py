"""Business logic for organizations and memberships."""

from django.db import transaction
from django.utils.text import slugify
from rest_framework.exceptions import ErrorDetail, PermissionDenied, ValidationError

from apps.accounts.models import User
from apps.audit import actions as audit_actions
from apps.audit.services import diff, record
from apps.organizations.models import Membership, Organization, OrganizationSequence, Role
from common.exceptions import LastOwnerError


def _unique_slug(name: str) -> str:
    base = slugify(name, allow_unicode=False)[:150] or "organization"
    slug = base
    suffix = 2
    while Organization.objects.filter(slug=slug).exists():
        slug = f"{base}-{suffix}"
        suffix += 1
    return slug


@transaction.atomic
def create_organization(*, user: User, name: str) -> Organization:
    """Create an organization and make its creator the OWNER, both or neither."""
    organization = Organization.objects.create(
        name=name.strip(), slug=_unique_slug(name), created_by=user
    )
    Membership.objects.create(user=user, organization=organization, role=Role.OWNER)
    return organization


def update_organization(*, organization: Organization, name: str) -> Organization:
    organization.name = name.strip()
    organization.save(update_fields=["name", "updated_at"])
    return organization


# --- Members -------------------------------------------------------------------------


def _ensure_can_manage_target(*, actor: Membership, target: Membership) -> None:
    """Only an OWNER may change or remove another OWNER."""
    if target.role == Role.OWNER and actor.role != Role.OWNER:
        raise PermissionDenied("Only an owner can change or remove another owner.")


def _ensure_can_grant(*, actor: Membership, role: str) -> None:
    if role == Role.OWNER and actor.role != Role.OWNER:
        raise PermissionDenied("Only an owner can grant the owner role.")


def _ensure_another_owner_remains(*, target: Membership) -> None:
    """Raise LastOwnerError if `target` is the last active owner of its organization.

    The active owner rows are locked (SELECT ... FOR UPDATE) so that two concurrent
    requests demoting two different owners cannot both see "another owner remains".
    """
    owners = list(
        Membership.objects.select_for_update()
        .filter(organization_id=target.organization_id, role=Role.OWNER, is_active=True)
        .order_by("pk")
        .values_list("pk", flat=True)
    )
    if owners == [target.pk]:
        raise LastOwnerError()


@transaction.atomic
def add_member(
    *, organization: Organization, actor: Membership, email: str, role: str
) -> Membership:
    _ensure_can_grant(actor=actor, role=role)
    user = User.objects.filter(email__iexact=email.strip()).first()
    if user is None:
        raise ValidationError(
            {
                "email": [
                    ErrorDetail("No user is registered with this email.", code="user_not_found")
                ]
            }
        )
    existing = Membership.objects.filter(organization=organization, user=user).first()
    if existing and existing.is_active:
        raise ValidationError(
            {"email": [ErrorDetail("This user is already a member.", code="already_member")]}
        )
    if existing:  # a removed or deactivated member comes back with the new role
        existing.role = role
        existing.is_active = True
        existing.save(update_fields=["role", "is_active", "updated_at"])
        membership = existing
    else:
        membership = Membership.objects.create(organization=organization, user=user, role=role)
    record(
        organization=organization,
        actor=actor.user,
        action=audit_actions.MEMBER_ADDED,
        resource=membership,
        changes={"after": {"user": user.email, "role": role}},
    )
    return membership


@transaction.atomic
def change_member(
    *,
    membership: Membership,
    actor: Membership,
    role: str | None = None,
    is_active: bool | None = None,
) -> Membership:
    if membership.pk == actor.pk:
        raise PermissionDenied("You cannot change your own membership.")
    _ensure_can_manage_target(actor=actor, target=membership)
    if role is not None:
        _ensure_can_grant(actor=actor, role=role)

    loses_ownership = (
        membership.role == Role.OWNER
        and membership.is_active
        and ((role is not None and role != Role.OWNER) or is_active is False)
    )
    if loses_ownership:
        _ensure_another_owner_remains(target=membership)

    before = {"role": membership.role, "is_active": membership.is_active}
    if role is not None:
        membership.role = role
    if is_active is not None:
        membership.is_active = is_active
    membership.save(update_fields=["role", "is_active", "updated_at"])
    record(
        organization=membership.organization,
        actor=actor.user,
        action=audit_actions.MEMBER_CHANGED,
        resource=membership,
        changes=diff(before, {"role": membership.role, "is_active": membership.is_active}),
        metadata={"user": membership.user.email},
    )
    return membership


@transaction.atomic
def remove_member(*, membership: Membership, actor: Membership) -> None:
    """Remove a member. A member may also remove themselves (leave the organization)."""
    if membership.pk != actor.pk:
        _ensure_can_manage_target(actor=actor, target=membership)
    if membership.role == Role.OWNER and membership.is_active:
        _ensure_another_owner_remains(target=membership)
    # Recorded before the delete, while the row still has its ID.
    record(
        organization=membership.organization,
        actor=actor.user,
        action=audit_actions.MEMBER_REMOVED,
        resource=membership,
        changes={"before": {"user": membership.user.email, "role": membership.role}},
    )
    membership.delete()


# --- Document numbers ------------------------------------------------------------------


def next_number(*, organization: Organization, key: str, width: int = 6) -> str:
    """Return the next document number, for example "PO-000001".

    Must run inside a transaction: the sequence row stays locked until the document that
    uses the number is saved and committed.
    """
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError("next_number() must be called inside transaction.atomic().")
    # INSERT ... ON CONFLICT DO NOTHING creates the counter the first time.
    OrganizationSequence.objects.bulk_create(
        [OrganizationSequence(organization=organization, key=key)], ignore_conflicts=True
    )
    sequence = OrganizationSequence.objects.select_for_update().get(
        organization=organization, key=key
    )
    sequence.last_value += 1
    sequence.save(update_fields=["last_value"])
    return f"{key}-{sequence.last_value:0{width}d}"
