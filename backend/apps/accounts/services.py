"""Business logic for user accounts."""

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.db import transaction
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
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


def request_password_reset(*, email: str) -> None:
    """Email a reset link if an active user has this address. Silent otherwise."""
    user = User.objects.filter(email__iexact=email.strip(), is_active=True).first()
    if user is None:
        return
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    link = f"{settings.FRONTEND_URL}/reset-password?uid={uid}&token={token}"
    send_mail(
        subject="Reset your password",
        message=(
            "Someone asked to reset the password of your Inventory account.\n\n"
            f"Open this link to choose a new password:\n{link}\n\n"
            "The link is valid for one hour. If you did not ask for this, ignore this email."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
    )


class InvalidResetTokenError(Exception):
    pass


@transaction.atomic
def confirm_password_reset(*, uid: str, token: str, new_password: str) -> User:
    """Set a new password if the uid/token pair is valid. The token stops working afterwards
    because it is derived from the current password hash."""
    user = get_user_from_uid(uid)
    if user is None or not default_token_generator.check_token(user, token):
        raise InvalidResetTokenError()
    change_password(user=user, new_password=new_password)
    return user


def get_user_from_uid(uid: str) -> User | None:
    try:
        pk = force_str(urlsafe_base64_decode(uid))
        return User.objects.get(pk=pk, is_active=True)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        return None
