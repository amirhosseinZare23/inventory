from drf_spectacular.utils import OpenApiExample, extend_schema
from rest_framework import generics, status
from rest_framework.response import Response

from apps.inventory.models import StockMovement
from apps.inventory.serializers import AdjustmentSerializer, StockMovementSerializer
from apps.inventory.services import adjust_stock
from common.exceptions import InvalidOperationError
from common.permissions import MANAGER_UP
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
