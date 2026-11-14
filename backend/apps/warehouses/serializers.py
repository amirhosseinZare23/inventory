from rest_framework import serializers

from apps.accounts.models import User
from apps.organizations.models import Membership
from apps.warehouses.models import Warehouse
from common.serializers import OrganizationScopedModelSerializer


class WarehouseSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Warehouse
        fields = ["id", "code", "name"]
        read_only_fields = fields


class WarehouseSerializer(OrganizationScopedModelSerializer):
    manager = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(), required=False, allow_null=True
    )

    class Meta:
        model = Warehouse
        fields = [
            "id",
            "name",
            "code",
            "address",
            "manager",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_code(self, value):
        value = value.strip().upper()
        return self.ensure_unique_in_organization(Warehouse, "code", value, lookup="iexact")

    def validate_manager(self, user):
        # User has no organization field, so the scoped mixin cannot restrict it.
        # The manager must be an active member of this organization.
        if (
            user is not None
            and not Membership.objects.filter(
                user=user, organization=self.organization, is_active=True
            ).exists()
        ):
            raise serializers.ValidationError(
                "The manager must be a member of this organization.", code="not_a_member"
            )
        return user
