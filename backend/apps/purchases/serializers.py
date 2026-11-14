from decimal import Decimal

from rest_framework import serializers

from apps.inventory.serializers import ProductRefSerializer
from apps.products.models import Product
from apps.purchases.models import PurchaseOrder, PurchaseOrderItem, PurchaseReceipt
from apps.suppliers.models import Supplier
from apps.suppliers.serializers import SupplierSummarySerializer
from apps.warehouses.models import Warehouse
from apps.warehouses.serializers import WarehouseSummarySerializer
from common.serializers import OrganizationScopedSerializerMixin

QUANTITY = {"max_digits": 14, "decimal_places": 3}
MONEY = {"max_digits": 14, "decimal_places": 2}


# --- Output --------------------------------------------------------------------------


class PurchaseOrderItemSerializer(serializers.ModelSerializer):
    product_detail = ProductRefSerializer(source="product", read_only=True)
    outstanding_quantity = serializers.DecimalField(**QUANTITY, read_only=True)

    class Meta:
        model = PurchaseOrderItem
        fields = [
            "id",
            "product",
            "product_detail",
            "quantity",
            "received_quantity",
            "outstanding_quantity",
            "unit_price",
        ]
        read_only_fields = fields


class PurchaseReceiptSerializer(serializers.ModelSerializer):
    received_by_email = serializers.EmailField(source="received_by.email", read_only=True)

    class Meta:
        model = PurchaseReceipt
        fields = ["id", "received_by", "received_by_email", "note", "created_at"]
        read_only_fields = fields


class PurchaseOrderSerializer(serializers.ModelSerializer):
    supplier_detail = SupplierSummarySerializer(source="supplier", read_only=True)
    warehouse_detail = WarehouseSummarySerializer(source="warehouse", read_only=True)
    items = PurchaseOrderItemSerializer(many=True, read_only=True)
    receipts = PurchaseReceiptSerializer(many=True, read_only=True)
    total_amount = serializers.DecimalField(**MONEY, read_only=True)
    created_by_email = serializers.EmailField(source="created_by.email", read_only=True)

    class Meta:
        model = PurchaseOrder
        fields = [
            "id",
            "number",
            "status",
            "supplier",
            "supplier_detail",
            "warehouse",
            "warehouse_detail",
            "note",
            "items",
            "receipts",
            "total_amount",
            "created_by",
            "created_by_email",
            "approved_by",
            "approved_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


# --- Input ---------------------------------------------------------------------------


class PurchaseItemInputSerializer(OrganizationScopedSerializerMixin, serializers.Serializer):
    product = serializers.PrimaryKeyRelatedField(queryset=Product.objects.all())
    quantity = serializers.DecimalField(**QUANTITY, min_value=Decimal("0.001"))
    unit_price = serializers.DecimalField(**MONEY, min_value=Decimal("0"))

    def validate_product(self, product):
        if not product.is_active:
            raise serializers.ValidationError("The product is inactive.", code="inactive")
        return product


class PurchaseOrderWriteSerializer(OrganizationScopedSerializerMixin, serializers.Serializer):
    supplier = serializers.PrimaryKeyRelatedField(queryset=Supplier.objects.all())
    warehouse = serializers.PrimaryKeyRelatedField(queryset=Warehouse.objects.all())
    note = serializers.CharField(required=False, allow_blank=True)
    items = PurchaseItemInputSerializer(many=True)

    def validate_supplier(self, supplier):
        if not supplier.is_active:
            raise serializers.ValidationError("The supplier is inactive.", code="inactive")
        return supplier

    def validate_warehouse(self, warehouse):
        if not warehouse.is_active:
            raise serializers.ValidationError("The warehouse is inactive.", code="inactive")
        return warehouse

    def validate_items(self, items):
        if not items:
            raise serializers.ValidationError("Add at least one item.", code="empty")
        products = [item["product"].pk for item in items]
        if len(products) != len(set(products)):
            raise serializers.ValidationError(
                "A product can appear only once in an order.", code="duplicate_product"
            )
        return items


class ReceiveItemSerializer(OrganizationScopedSerializerMixin, serializers.Serializer):
    product = serializers.PrimaryKeyRelatedField(queryset=Product.objects.all())
    quantity = serializers.DecimalField(**QUANTITY, min_value=Decimal("0.001"))


class PurchaseReceiveSerializer(serializers.Serializer):
    items = ReceiveItemSerializer(
        many=True,
        required=False,
        help_text="Lines to receive. Leave out to receive everything still outstanding.",
    )
    note = serializers.CharField(required=False, allow_blank=True, default="")
