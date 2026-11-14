from rest_framework import serializers

from apps.customers.models import Customer
from common.serializers import OrganizationScopedModelSerializer


class CustomerSerializer(OrganizationScopedModelSerializer):
    class Meta:
        model = Customer
        fields = [
            "id",
            "name",
            "email",
            "phone",
            "address",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_name(self, value):
        return self.ensure_unique_in_organization(Customer, "name", value.strip(), lookup="iexact")


class CustomerSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = ["id", "name"]
        read_only_fields = fields
