"""Business logic for organizations and memberships."""

from django.db import transaction
from django.utils.text import slugify

from apps.accounts.models import User
from apps.organizations.models import Membership, Organization, Role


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
