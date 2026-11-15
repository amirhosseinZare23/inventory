"""Query parameters and response shapes of the reports (used for validation and Swagger)."""

from rest_framework import serializers

from apps.warehouses.models import Warehouse
from common.serializers import OrganizationScopedSerializerMixin


class ReportQuerySerializer(OrganizationScopedSerializerMixin, serializers.Serializer):
    date_from = serializers.DateField(required=False, help_text="First day, inclusive.")
    date_to = serializers.DateField(required=False, help_text="Last day, inclusive.")
    warehouse = serializers.PrimaryKeyRelatedField(queryset=Warehouse.objects.all(), required=False)

    def validate(self, attrs):
        if (
            attrs.get("date_from")
            and attrs.get("date_to")
            and attrs["date_from"] > attrs["date_to"]
        ):
            raise serializers.ValidationError(
                {
                    "date_to": [
                        serializers.ErrorDetail(
                            "Must not be before date_from.", code="invalid_range"
                        )
                    ]
                }
            )
        return attrs


class ValuationItemSerializer(serializers.Serializer):
    product = serializers.IntegerField()
    sku = serializers.CharField()
    name = serializers.CharField()
    quantity = serializers.DecimalField(max_digits=20, decimal_places=3)
    unit_cost = serializers.DecimalField(max_digits=14, decimal_places=2)
    value = serializers.DecimalField(max_digits=24, decimal_places=2)


class ValuationWarehouseSerializer(serializers.Serializer):
    warehouse = serializers.IntegerField()
    code = serializers.CharField()
    name = serializers.CharField()
    value = serializers.DecimalField(max_digits=24, decimal_places=2)


class ValuationReportSerializer(serializers.Serializer):
    items = ValuationItemSerializer(many=True)
    warehouses = ValuationWarehouseSerializer(many=True)
    total_value = serializers.DecimalField(max_digits=24, decimal_places=2)


class MovementReportItemSerializer(serializers.Serializer):
    product = serializers.IntegerField()
    sku = serializers.CharField()
    name = serializers.CharField()
    total_in = serializers.DecimalField(max_digits=20, decimal_places=3)
    total_out = serializers.DecimalField(max_digits=20, decimal_places=3)
    net = serializers.DecimalField(max_digits=20, decimal_places=3)


class MovementReportSerializer(serializers.Serializer):
    date_from = serializers.DateField(allow_null=True)
    date_to = serializers.DateField(allow_null=True)
    items = MovementReportItemSerializer(many=True)


class TopProductSerializer(serializers.Serializer):
    product = serializers.IntegerField()
    sku = serializers.CharField()
    name = serializers.CharField()
    quantity = serializers.DecimalField(max_digits=20, decimal_places=3)


class SupplierTotalSerializer(serializers.Serializer):
    supplier = serializers.IntegerField()
    name = serializers.CharField()
    orders = serializers.IntegerField()
    value = serializers.DecimalField(max_digits=24, decimal_places=2)


class CustomerTotalSerializer(serializers.Serializer):
    customer = serializers.IntegerField()
    name = serializers.CharField()
    orders = serializers.IntegerField()
    value = serializers.DecimalField(max_digits=24, decimal_places=2)


class PurchaseReportSerializer(serializers.Serializer):
    date_from = serializers.DateField(allow_null=True)
    date_to = serializers.DateField(allow_null=True)
    suppliers = SupplierTotalSerializer(many=True)
    top_products = TopProductSerializer(many=True)


class SalesReportSerializer(serializers.Serializer):
    date_from = serializers.DateField(allow_null=True)
    date_to = serializers.DateField(allow_null=True)
    customers = CustomerTotalSerializer(many=True)
    top_products = TopProductSerializer(many=True)


class ReportExportRequestSerializer(ReportQuerySerializer):
    report = serializers.ChoiceField(choices=["inventory", "movements", "purchases", "sales"])

    def to_filters(self) -> dict:
        """JSON-safe filters to store on the export."""
        data = self.validated_data
        filters = {}
        for name in ("date_from", "date_to"):
            if data.get(name):
                filters[name] = data[name].isoformat()
        if data.get("warehouse"):
            filters["warehouse"] = data["warehouse"].pk
        return filters


class ReportExportSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    report = serializers.CharField()
    filters = serializers.DictField()
    status = serializers.ChoiceField(choices=["PENDING", "RUNNING", "DONE", "FAILED"])
    file_url = serializers.SerializerMethodField()
    created_at = serializers.DateTimeField()
    finished_at = serializers.DateTimeField(allow_null=True)

    def get_file_url(self, export) -> str | None:
        if export.status != "DONE" or not export.file:
            return None
        request = self.context.get("request")
        return request.build_absolute_uri(export.file.url) if request else export.file.url


class DashboardSerializer(serializers.Serializer):
    inventory_value = serializers.DecimalField(max_digits=24, decimal_places=2)
    low_stock_count = serializers.IntegerField()
    purchases_awaiting_approval = serializers.IntegerField()
    purchases_awaiting_receipt = serializers.IntegerField()
    sales_awaiting_dispatch = serializers.IntegerField()
