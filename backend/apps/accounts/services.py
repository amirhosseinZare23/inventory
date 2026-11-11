"""Business logic for user accounts."""

from django.db import transaction
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from apps.accounts.models import User


def register_user(*, email: str, full_name: str, password: str) -> User:
    """Create an active user. The password must already be validated."""
    return User.objects.create_user(email=email, password=password, full_name=full_name)


def revoke_all_refresh_tokens(user: User) -> None:
    """Blacklist every refresh token issued to the user, logging out all sessions."""
    for token in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=token)


@transaction.atomic
def change_password(*, user: User, new_password: str) -> None:
    """Set a new password and end all other sessions. Validation happens in the serializer."""
    user.set_password(new_password)
    user.save(update_fields=["password"])
    revoke_all_refresh_tokens(user)
