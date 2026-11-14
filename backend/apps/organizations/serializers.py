from rest_framework import serializers

from apps.organizations.models import Membership, Organization, Role


class OrganizationSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Organization
        fields = ["id", "name", "slug"]
        read_only_fields = fields


class OrganizationSerializer(serializers.ModelSerializer):
    my_role = serializers.SerializerMethodField(help_text="Role of the current user.")

    class Meta:
        model = Organization
        fields = ["id", "name", "slug", "is_active", "my_role", "created_at", "updated_at"]
        read_only_fields = ["id", "slug", "is_active", "my_role", "created_at", "updated_at"]

    def get_my_role(self, obj) -> str | None:
        # Annotated by the viewset queryset to avoid one query per organization.
        return getattr(obj, "my_role", None)

    def validate_name(self, value):
        if not value.strip():
            raise serializers.ValidationError("This field may not be blank.", code="blank")
        return value.strip()


class MyMembershipSerializer(serializers.ModelSerializer):
    organization = OrganizationSummarySerializer(read_only=True)
    role = serializers.ChoiceField(choices=Role.choices, read_only=True)

    class Meta:
        model = Membership
        fields = ["organization", "role"]


class MemberUserSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    email = serializers.EmailField(read_only=True)
    full_name = serializers.CharField(read_only=True)


class MemberSerializer(serializers.ModelSerializer):
    user = MemberUserSerializer(read_only=True)

    class Meta:
        model = Membership
        fields = ["id", "user", "role", "is_active", "created_at", "updated_at"]
        read_only_fields = fields


class MemberCreateSerializer(serializers.Serializer):
    email = serializers.EmailField(help_text="Email of an existing user.")
    role = serializers.ChoiceField(choices=Role.choices)


class MemberUpdateSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=Role.choices, required=False)
    is_active = serializers.BooleanField(required=False)
