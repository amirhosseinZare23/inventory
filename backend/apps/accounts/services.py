"""Business logic for user accounts."""

from apps.accounts.models import User


def register_user(*, email: str, full_name: str, password: str) -> User:
    """Create an active user. The password must already be validated."""
    return User.objects.create_user(email=email, password=password, full_name=full_name)
