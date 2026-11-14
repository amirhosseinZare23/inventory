from decimal import Decimal

from rest_framework import serializers

from apps.products.models import Category, Product, ProductImport, Unit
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


class ProductSerializer(OrganizationScopedModelSerializer):
    purchase_price = serializers.DecimalField(
        max_digits=14, decimal_places=2, min_value=Decimal("0"), required=False
    )
    selling_price = serializers.DecimalField(
        max_digits=14, decimal_places=2, min_value=Decimal("0"), required=False
    )
    minimum_stock = serializers.DecimalField(
        max_digits=14, decimal_places=3, min_value=Decimal("0"), required=False
    )
    category_detail = CategorySummarySerializer(source="category", read_only=True)
    unit_detail = UnitSummarySerializer(source="unit", read_only=True)

    class Meta:
        model = Product
        fields = [
            "id",
            "name",
            "sku",
            "barcode",
            "description",
            "category",
            "category_detail",
            "unit",
            "unit_detail",
            "purchase_price",
            "selling_price",
            "minimum_stock",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_sku(self, value):
        value = value.strip().upper()
        if not value:
            raise serializers.ValidationError("This field may not be blank.", code="blank")
        return self.ensure_unique_in_organization(Product, "sku", value)

    def validate_barcode(self, value):
        return self.ensure_unique_in_organization(Product, "barcode", value.strip())

    def validate_category(self, category):
        if category is not None and not category.is_active:
            raise serializers.ValidationError("The category is not active.", code="inactive")
        return category


MAX_IMPORT_SIZE = 2 * 1024 * 1024  # 2 MB


class ProductImportUploadSerializer(serializers.Serializer):
    file = serializers.FileField(
        help_text="CSV with columns name, sku, barcode, category, unit, purchase_price, "
        "selling_price, minimum_stock. UTF-8. At most 2 MB."
    )

    def validate_file(self, file):
        if file.size > MAX_IMPORT_SIZE:
            raise serializers.ValidationError("The file is larger than 2 MB.", code="too_large")
        if not file.name.lower().endswith(".csv"):
            raise serializers.ValidationError("Upload a .csv file.", code="invalid_type")
        return file


class ProductImportRowErrorSerializer(serializers.Serializer):
    row = serializers.IntegerField()
    errors = serializers.DictField(child=serializers.ListField(child=serializers.CharField()))


class ProductImportSerializer(serializers.ModelSerializer):
    errors = ProductImportRowErrorSerializer(many=True, read_only=True)

    class Meta:
        model = ProductImport
        fields = [
            "id",
            "status",
            "total_rows",
            "created_count",
            "errors",
            "created_at",
            "finished_at",
        ]
        read_only_fields = fields
