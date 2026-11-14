from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.accounts.models import User, UserManager
from apps.accounts.services import get_user_from_uid, register_user
from apps.organizations.serializers import MyMembershipSerializer


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "email", "full_name", "preferred_language"]
        read_only_fields = fields


class MeSerializer(serializers.ModelSerializer):
    """The current user and the organizations they belong to. Email cannot be changed here."""

    memberships = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "email", "full_name", "preferred_language", "memberships"]
        read_only_fields = ["id", "email", "memberships"]

    @extend_schema_field(MyMembershipSerializer(many=True))
    def get_memberships(self, user):
        memberships = (
            user.memberships.filter(is_active=True, organization__is_active=True)
            .select_related("organization")
            .order_by("organization__name")
        )
        return MyMembershipSerializer(memberships, many=True).data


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


def _validate_new_password(password, user):
    try:
        password_validation.validate_password(password, user=user)
    except DjangoValidationError as exc:
        raise serializers.ValidationError(
            [serializers.ErrorDetail(m, code="password_invalid") for m in exc.messages]
        ) from exc
    return password


class PasswordChangeSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True, style={"input_type": "password"})
    new_password = serializers.CharField(write_only=True, style={"input_type": "password"})

    def validate_old_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError(
                "The current password is not correct.", code="invalid_password"
            )
        return value

    def validate_new_password(self, value):
        return _validate_new_password(value, self.context["request"].user)


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(write_only=True, style={"input_type": "password"})

    def validate(self, attrs):
        user = get_user_from_uid(attrs["uid"])
        _validate_password_field(attrs["new_password"], user)
        return attrs


def _validate_password_field(password, user):
    try:
        _validate_new_password(password, user)
    except serializers.ValidationError as exc:
        raise serializers.ValidationError({"new_password": exc.detail}) from exc


class DetailSerializer(serializers.Serializer):
    detail = serializers.CharField()
