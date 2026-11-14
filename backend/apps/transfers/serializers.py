from decimal import Decimal

from rest_framework import serializers

from apps.inventory.serializers import ProductRefSerializer
from apps.products.models import Product
from apps.transfers.models import StockTransfer, StockTransferItem
from apps.warehouses.models import Warehouse
from apps.warehouses.serializers import WarehouseSummarySerializer
from common.serializers import OrganizationScopedSerializerMixin


class StockTransferItemSerializer(serializers.ModelSerializer):
    product_detail = ProductRefSerializer(source="product", read_only=True)

    class Meta:
        model = StockTransferItem
        fields = ["id", "product", "product_detail", "quantity"]
        read_only_fields = fields


class StockTransferSerializer(serializers.ModelSerializer):
    source_detail = WarehouseSummarySerializer(source="source", read_only=True)
    destination_detail = WarehouseSummarySerializer(source="destination", read_only=True)
    items = StockTransferItemSerializer(many=True, read_only=True)
    created_by_email = serializers.EmailField(source="created_by.email", read_only=True)

    class Meta:
        model = StockTransfer
        fields = [
            "id",
            "number",
            "status",
            "source",
            "source_detail",
            "destination",
            "destination_detail",
            "note",
            "items",
            "created_by",
            "created_by_email",
            "shipped_by",
            "shipped_at",
            "received_by",
            "received_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class TransferItemInputSerializer(OrganizationScopedSerializerMixin, serializers.Serializer):
    product = serializers.PrimaryKeyRelatedField(queryset=Product.objects.all())
    quantity = serializers.DecimalField(max_digits=14, decimal_places=3, min_value=Decimal("0.001"))

    def validate_product(self, product):
        if not product.is_active:
            raise serializers.ValidationError("The product is inactive.", code="inactive")
        return product


class StockTransferWriteSerializer(OrganizationScopedSerializerMixin, serializers.Serializer):
    source = serializers.PrimaryKeyRelatedField(queryset=Warehouse.objects.all())
    destination = serializers.PrimaryKeyRelatedField(queryset=Warehouse.objects.all())
    note = serializers.CharField(required=False, allow_blank=True)
    items = TransferItemInputSerializer(many=True)

    def _active(self, warehouse):
        if not warehouse.is_active:
            raise serializers.ValidationError("The warehouse is inactive.", code="inactive")
        return warehouse

    validate_source = _active
    validate_destination = _active

    def validate_items(self, items):
        if not items:
            raise serializers.ValidationError("Add at least one item.", code="empty")
        products = [item["product"].pk for item in items]
        if len(products) != len(set(products)):
            raise serializers.ValidationError(
                "A product can appear only once in a transfer.", code="duplicate_product"
            )
        return items

    def validate(self, attrs):
        # On PATCH only one side may be sent; compare with the stored value.
        instance = self.context.get("instance")
        source = attrs.get("source", getattr(instance, "source", None))
        destination = attrs.get("destination", getattr(instance, "destination", None))
        if source is not None and source == destination:
            raise serializers.ValidationError(
                {
                    "destination": [
                        serializers.ErrorDetail(
                            "The destination must be different from the source.",
                            code="same_warehouse",
                        )
                    ]
                }
            )
        return attrs
