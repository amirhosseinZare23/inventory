from decimal import Decimal

from rest_framework import serializers

from apps.customers.models import Customer
from apps.customers.serializers import CustomerSummarySerializer
from apps.inventory.serializers import ProductRefSerializer
from apps.products.models import Product
from apps.sales.models import SalesOrder, SalesOrderItem
from apps.warehouses.models import Warehouse
from apps.warehouses.serializers import WarehouseSummarySerializer
from common.serializers import OrganizationScopedSerializerMixin

QUANTITY = {"max_digits": 14, "decimal_places": 3}
MONEY = {"max_digits": 14, "decimal_places": 2}


class SalesOrderItemSerializer(serializers.ModelSerializer):
    product_detail = ProductRefSerializer(source="product", read_only=True)

    class Meta:
        model = SalesOrderItem
        fields = ["id", "product", "product_detail", "quantity", "unit_price"]
        read_only_fields = fields


class SalesOrderSerializer(serializers.ModelSerializer):
    customer_detail = CustomerSummarySerializer(source="customer", read_only=True)
    warehouse_detail = WarehouseSummarySerializer(source="warehouse", read_only=True)
    items = SalesOrderItemSerializer(many=True, read_only=True)
    total_amount = serializers.DecimalField(**MONEY, read_only=True)
    created_by_email = serializers.EmailField(source="created_by.email", read_only=True)
    dispatched_by_email = serializers.EmailField(
        source="dispatched_by.email", read_only=True, allow_null=True, default=None
    )

    class Meta:
        model = SalesOrder
        fields = [
            "id",
            "number",
            "status",
            "customer",
            "customer_detail",
            "warehouse",
            "warehouse_detail",
            "note",
            "items",
            "total_amount",
            "created_by",
            "created_by_email",
            "confirmed_by",
            "confirmed_at",
            "dispatched_by",
            "dispatched_by_email",
            "dispatched_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class SalesItemInputSerializer(OrganizationScopedSerializerMixin, serializers.Serializer):
    product = serializers.PrimaryKeyRelatedField(queryset=Product.objects.all())
    quantity = serializers.DecimalField(**QUANTITY, min_value=Decimal("0.001"))
    unit_price = serializers.DecimalField(
        **MONEY,
        min_value=Decimal("0"),
        required=False,
        help_text="Defaults to the product's selling price.",
    )

    def validate_product(self, product):
        if not product.is_active:
            raise serializers.ValidationError("The product is inactive.", code="inactive")
        return product


class SalesOrderWriteSerializer(OrganizationScopedSerializerMixin, serializers.Serializer):
    customer = serializers.PrimaryKeyRelatedField(queryset=Customer.objects.all())
    warehouse = serializers.PrimaryKeyRelatedField(queryset=Warehouse.objects.all())
    note = serializers.CharField(required=False, allow_blank=True)
    items = SalesItemInputSerializer(many=True)

    def validate_customer(self, customer):
        if not customer.is_active:
            raise serializers.ValidationError("The customer is inactive.", code="inactive")
        return customer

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
