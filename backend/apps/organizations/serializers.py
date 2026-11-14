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
