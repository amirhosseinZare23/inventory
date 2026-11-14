from rest_framework import serializers

from apps.products.models import Category, Unit
from common.serializers import OrganizationScopedModelSerializer


class CategorySerializer(OrganizationScopedModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "parent", "is_active", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_name(self, value):
        return value.strip()

    def validate_parent(self, parent):
        if parent is None or self.instance is None:
            return parent
        # Walk up from the new parent. Meeting this category means a cycle:
        # the category would become its own ancestor.
        node = parent
        while node is not None:
            if node.pk == self.instance.pk:
                raise serializers.ValidationError(
                    "A category cannot be placed under itself or one of its children.",
                    code="cycle",
                )
            node = node.parent
        return parent

    def validate(self, attrs):
        name = attrs.get("name", getattr(self.instance, "name", None))
        parent = attrs.get("parent", getattr(self.instance, "parent", None))
        try:
            self.ensure_unique_in_organization(
                Category, "name", name, lookup="iexact", parent=parent
            )
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({"name": exc.detail}) from exc
        return attrs


class UnitSerializer(OrganizationScopedModelSerializer):
    class Meta:
        model = Unit
        fields = ["id", "name", "symbol", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_name(self, value):
        return self.ensure_unique_in_organization(Unit, "name", value.strip(), lookup="iexact")


class CategorySummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name"]
        read_only_fields = fields


class UnitSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Unit
        fields = ["id", "name", "symbol"]
        read_only_fields = fields
