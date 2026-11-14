import pytest
from django.db import IntegrityError

from apps.accounts.models import User

pytestmark = pytest.mark.django_db


def test_create_user_normalizes_email_to_lowercase():
    user = User.objects.create_user(email="  Sara@Example.COM ", password="x")
    assert user.email == "sara@example.com"


def test_create_user_without_email_raises():
    with pytest.raises(ValueError):
        User.objects.create_user(email="", password="x")


def test_password_is_hashed():
    user = User.objects.create_user(email="a@example.com", password="secret-123")
    assert user.password != "secret-123"
    assert user.check_password("secret-123")


def test_email_is_unique_case_insensitive():
    User.objects.create_user(email="a@example.com", password="x")
    with pytest.raises(IntegrityError):
        # Bypass save() normalization to prove the database constraint itself.
        User.objects.bulk_create([User(email="A@EXAMPLE.COM", password="x")])


def test_create_superuser_sets_staff_flags():
    user = User.objects.create_superuser(email="root@example.com", password="x")
    assert user.is_staff and user.is_superuser
