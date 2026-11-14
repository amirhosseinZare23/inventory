from decimal import Decimal

from rest_framework import serializers

from apps.inventory.models import AdjustmentReason, InventoryBalance, StockMovement
from apps.products.models import Product
from apps.products.serializers import UnitSummarySerializer
from apps.warehouses.models import Warehouse
from apps.warehouses.serializers import WarehouseSummarySerializer
from common.serializers import OrganizationScopedSerializerMixin


class ProductRefSerializer(serializers.ModelSerializer):
    unit = UnitSummarySerializer(read_only=True)

    class Meta:
        model = Product
        fields = ["id", "sku", "name", "unit"]
        read_only_fields = fields


class StockMovementSerializer(serializers.ModelSerializer):
    product_detail = ProductRefSerializer(source="product", read_only=True)
    warehouse_detail = WarehouseSummarySerializer(source="warehouse", read_only=True)
    created_by_email = serializers.EmailField(source="created_by.email", read_only=True)

    class Meta:
        model = StockMovement
        fields = [
            "id",
            "product",
            "product_detail",
            "warehouse",
            "warehouse_detail",
            "movement_type",
            "quantity",
            "balance_after",
            "reason",
            "note",
            "reference_type",
            "reference_id",
            "created_by",
            "created_by_email",
            "created_at",
        ]
        read_only_fields = fields


class AdjustmentSerializer(OrganizationScopedSerializerMixin, serializers.Serializer):
    product = serializers.PrimaryKeyRelatedField(queryset=Product.objects.all())
    warehouse = serializers.PrimaryKeyRelatedField(queryset=Warehouse.objects.all())
    quantity = serializers.DecimalField(
        max_digits=14,
        decimal_places=3,
        help_text="Signed: positive adds stock, negative removes it.",
    )
    reason = serializers.ChoiceField(choices=AdjustmentReason.choices)
    note = serializers.CharField(required=False, allow_blank=True, default="")

    def validate_quantity(self, value):
        if value == Decimal("0"):
            raise serializers.ValidationError("The quantity cannot be zero.", code="zero")
        return value

    def validate_product(self, product):
        if not product.is_active:
            raise serializers.ValidationError("The product is inactive.", code="inactive")
        return product

    def validate_warehouse(self, warehouse):
        if not warehouse.is_active:
            raise serializers.ValidationError("The warehouse is inactive.", code="inactive")
        return warehouse


class InventoryBalanceSerializer(serializers.ModelSerializer):
    product_detail = ProductRefSerializer(source="product", read_only=True)
    warehouse_detail = WarehouseSummarySerializer(source="warehouse", read_only=True)

    class Meta:
        model = InventoryBalance
        fields = [
            "id",
            "product",
            "product_detail",
            "warehouse",
            "warehouse_detail",
            "quantity",
            "updated_at",
        ]
        read_only_fields = fields


class ProductStockSerializer(serializers.ModelSerializer):
    unit = UnitSummarySerializer(read_only=True)
    total_quantity = serializers.DecimalField(max_digits=14, decimal_places=3, read_only=True)

    class Meta:
        model = Product
        fields = ["id", "sku", "name", "unit", "minimum_stock", "total_quantity", "is_active"]
        read_only_fields = fields
