from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.accounts.models import User, UserManager
from apps.accounts.services import register_user


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "email", "full_name", "preferred_language"]
        read_only_fields = fields


class MeSerializer(serializers.ModelSerializer):
    """The current user. Email cannot be changed here."""

    class Meta:
        model = User
        fields = ["id", "email", "full_name", "preferred_language"]
        read_only_fields = ["id", "email"]


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    full_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    password = serializers.CharField(write_only=True, style={"input_type": "password"})

    def validate_email(self, value):
        email = UserManager.normalize_email_address(value)
        if User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError(
                "A user with this email already exists.", code="unique"
            )
        return email

    def validate(self, attrs):
        candidate = User(email=attrs["email"], full_name=attrs.get("full_name", ""))
        try:
            password_validation.validate_password(attrs["password"], user=candidate)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(
                {
                    "password": [
                        serializers.ErrorDetail(m, code="password_invalid") for m in exc.messages
                    ]
                }
            ) from exc
        return attrs

    def create(self, validated_data):
        return register_user(
            email=validated_data["email"],
            full_name=validated_data.get("full_name", ""),
            password=validated_data["password"],
        )

    def to_representation(self, instance):
        return UserSerializer(instance).data
