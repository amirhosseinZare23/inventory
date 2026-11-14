from drf_spectacular.utils import OpenApiExample, extend_schema, extend_schema_view
from rest_framework import generics, mixins, status, viewsets
from rest_framework.response import Response

from apps.inventory.filters import BalanceFilter, MovementFilter
from apps.inventory.models import StockMovement
from apps.inventory.selectors import (
    balance_list,
    inventory_summary,
    low_stock_products,
    movement_list,
)
from apps.inventory.serializers import (
    AdjustmentSerializer,
    InventoryBalanceSerializer,
    ProductStockSerializer,
    StockMovementSerializer,
)
from apps.inventory.services import adjust_stock
from common.exceptions import InvalidOperationError
from common.permissions import ANY_MEMBER, MANAGER_UP
from common.schema import IDEMPOTENCY_HEADER, ErrorResponseSerializer
from common.tenancy import OrganizationScopedMixin


class AdjustmentView(OrganizationScopedMixin, generics.GenericAPIView):
    queryset = StockMovement.objects.all()
    serializer_class = AdjustmentSerializer
    role_map = {"post": MANAGER_UP}

    @extend_schema(
        tags=["Inventory"],
        summary="Adjust stock manually",
        description="Creates an INITIAL movement (reason `INITIAL_STOCK`, once per product and "
        "warehouse) or an ADJUSTMENT movement (any other reason). A negative quantity removes "
        "stock and fails with 409 `insufficient_stock` if the warehouse does not have enough. "
        "Send an `Idempotency-Key` to make retries safe: a repeated key returns the original "
        "movement with 200. Roles: OWNER, ADMIN, MANAGER.",
        parameters=[IDEMPOTENCY_HEADER],
        request=AdjustmentSerializer,
        responses={
            201: StockMovementSerializer,
            200: StockMovementSerializer,
            400: ErrorResponseSerializer,
            403: ErrorResponseSerializer,
            409: ErrorResponseSerializer,
        },
        examples=[
            OpenApiExample(
                "Initial stock",
                value={
                    "product": 10,
                    "warehouse": 1,
                    "quantity": "100.000",
                    "reason": "INITIAL_STOCK",
                },
                request_only=True,
            ),
            OpenApiExample(
                "Remove damaged goods",
                value={
                    "product": 10,
                    "warehouse": 1,
                    "quantity": "-5.000",
                    "reason": "DAMAGE",
                    "note": "Broken during handling",
                },
                request_only=True,
            ),
        ],
    )
    def post(self, request):
        key = request.headers.get("Idempotency-Key", "").strip() or None
        if key and len(key) > 64:
            raise InvalidOperationError(
                "The Idempotency-Key header can have at most 64 characters.",
                code="invalid_idempotency_key",
            )
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        movement, created = adjust_stock(
            organization=request.organization,
            user=request.user,
            idempotency_key=key,
            **serializer.validated_data,
        )
        return Response(
            StockMovementSerializer(movement).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


READ_ERRORS = {401: ErrorResponseSerializer, 403: ErrorResponseSerializer}


@extend_schema_view(
    list=extend_schema(
        summary="List stock balances", responses={200: InventoryBalanceSerializer, **READ_ERRORS}
    ),
    retrieve=extend_schema(
        summary="Get a stock balance",
        responses={200: InventoryBalanceSerializer, 404: ErrorResponseSerializer, **READ_ERRORS},
    ),
)
@extend_schema(tags=["Inventory"])
class InventoryBalanceViewSet(OrganizationScopedMixin, viewsets.ReadOnlyModelViewSet):
    """Current quantity per product and warehouse. Read-only: stock changes only through
    adjustments and business documents."""

    queryset = balance_list()
    serializer_class = InventoryBalanceSerializer
    role_map = {"default": ANY_MEMBER}
    filterset_class = BalanceFilter
    search_fields = ["product__name", "product__sku"]
    ordering_fields = ["quantity", "product__name", "warehouse__name"]
    lookup_value_regex = r"\d+"


@extend_schema_view(
    list=extend_schema(
        summary="List stock movements",
        description="The full, immutable history of stock changes, newest first.",
        responses={200: StockMovementSerializer, **READ_ERRORS},
    ),
)
@extend_schema(tags=["Inventory"])
class StockMovementViewSet(OrganizationScopedMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    queryset = movement_list()
    serializer_class = StockMovementSerializer
    role_map = {"default": ANY_MEMBER}
    filterset_class = MovementFilter
    search_fields = ["product__name", "product__sku", "note"]
    ordering_fields = ["created_at"]


class _ProductStockView(OrganizationScopedMixin, generics.ListAPIView):
    serializer_class = ProductStockSerializer
    role_map = {"default": ANY_MEMBER}
    search_fields = ["name", "sku"]
    ordering_fields = ["name", "sku", "total_quantity"]
    filterset_fields = []


@extend_schema(
    tags=["Inventory"],
    summary="Total stock per product",
    description="Every product with its quantity summed over all warehouses. Products "
    "without stock appear with 0.",
    responses={200: ProductStockSerializer, **READ_ERRORS},
)
class InventorySummaryView(_ProductStockView):
    queryset = inventory_summary()


@extend_schema(
    tags=["Inventory"],
    summary="Products below minimum stock",
    description="Active products whose total quantity over all warehouses is below "
    "`minimum_stock`. Products with a minimum of 0 are never listed.",
    responses={200: ProductStockSerializer, **READ_ERRORS},
)
class LowStockView(_ProductStockView):
    queryset = low_stock_products()
