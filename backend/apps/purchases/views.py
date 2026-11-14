from drf_spectacular.utils import OpenApiExample, extend_schema, extend_schema_view
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.purchases import services
from apps.purchases.filters import PurchaseOrderFilter
from apps.purchases.selectors import purchase_order_list
from apps.purchases.serializers import (
    PurchaseOrderSerializer,
    PurchaseOrderWriteSerializer,
    PurchaseReceiveSerializer,
)
from apps.purchases.services import create_purchase_order, update_purchase_order
from common.exceptions import InvalidOperationError
from common.permissions import ANY_MEMBER, MANAGER_UP, OPERATOR_UP
from common.schema import IDEMPOTENCY_HEADER, ErrorResponseSerializer
from common.tenancy import OrganizationScopedMixin

ERRORS = {
    400: ErrorResponseSerializer,
    401: ErrorResponseSerializer,
    403: ErrorResponseSerializer,
    404: ErrorResponseSerializer,
}

CREATE_EXAMPLE = OpenApiExample(
    "Order 100 bearings",
    value={
        "supplier": 5,
        "warehouse": 1,
        "note": "",
        "items": [{"product": 10, "quantity": "100.000", "unit_price": "12.50"}],
    },
    request_only=True,
)


@extend_schema_view(
    list=extend_schema(summary="List purchase orders"),
    retrieve=extend_schema(
        summary="Get a purchase order", responses={200: PurchaseOrderSerializer, **ERRORS}
    ),
    create=extend_schema(
        summary="Create a purchase order",
        description="Creates a DRAFT order with its items. Does not change stock. "
        "Roles: OWNER, ADMIN, MANAGER, OPERATOR.",
        request=PurchaseOrderWriteSerializer,
        responses={201: PurchaseOrderSerializer, **ERRORS},
        examples=[CREATE_EXAMPLE],
    ),
    partial_update=extend_schema(
        summary="Update a draft purchase order",
        description="Only DRAFT orders can be changed (otherwise 409 `invalid_state`). "
        "Sending `items` replaces all lines. Roles: OWNER, ADMIN, MANAGER, OPERATOR.",
        request=PurchaseOrderWriteSerializer,
        responses={200: PurchaseOrderSerializer, 409: ErrorResponseSerializer, **ERRORS},
    ),
)
@extend_schema(tags=["Purchases"])
class PurchaseOrderViewSet(
    OrganizationScopedMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    queryset = purchase_order_list()
    serializer_class = PurchaseOrderSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]
    role_map = {
        "default": ANY_MEMBER,
        "create": OPERATOR_UP,
        "partial_update": OPERATOR_UP,
        "submit": OPERATOR_UP,
        "approve": MANAGER_UP,
        "reject": MANAGER_UP,
        "cancel": MANAGER_UP,
        "receive": OPERATOR_UP,
    }
    filterset_class = PurchaseOrderFilter
    search_fields = ["number", "supplier__name"]
    ordering_fields = ["created_at", "number"]
    lookup_value_regex = r"\d+"

    def get_serializer_class(self):
        if self.action in ("create", "partial_update"):
            return PurchaseOrderWriteSerializer
        return PurchaseOrderSerializer

    def _respond(self, order, http_status=status.HTTP_200_OK):
        # Reload through the selector to include totals and related rows.
        fresh = self.get_queryset().get(pk=order.pk)
        return Response(PurchaseOrderSerializer(fresh).data, status=http_status)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = create_purchase_order(
            organization=request.organization, user=request.user, **serializer.validated_data
        )
        return self._respond(order, status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        order = self.get_object()
        serializer = self.get_serializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        order = update_purchase_order(order=order, **serializer.validated_data)
        return self._respond(order)

    def _run(self, service):
        order = service(order=self.get_object(), user=self.request.user)
        return self._respond(order)

    @extend_schema(
        summary="Submit a purchase order for approval",
        description="DRAFT -> SUBMITTED. Roles: OWNER, ADMIN, MANAGER, OPERATOR.",
        request=None,
        responses={200: PurchaseOrderSerializer, 409: ErrorResponseSerializer, **ERRORS},
    )
    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        return self._run(services.submit_order)

    @extend_schema(
        summary="Approve a purchase order",
        description="SUBMITTED -> APPROVED. Records who approved and when. "
        "Roles: OWNER, ADMIN, MANAGER.",
        request=None,
        responses={200: PurchaseOrderSerializer, 409: ErrorResponseSerializer, **ERRORS},
    )
    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        return self._run(services.approve_order)

    @extend_schema(
        summary="Reject a purchase order",
        description="SUBMITTED -> REJECTED. Roles: OWNER, ADMIN, MANAGER.",
        request=None,
        responses={200: PurchaseOrderSerializer, 409: ErrorResponseSerializer, **ERRORS},
    )
    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        return self._run(services.reject_order)

    @extend_schema(
        summary="Cancel a purchase order",
        description="DRAFT, SUBMITTED or APPROVED -> CANCELLED. An order with received goods "
        "cannot be cancelled. Roles: OWNER, ADMIN, MANAGER.",
        request=None,
        responses={200: PurchaseOrderSerializer, 409: ErrorResponseSerializer, **ERRORS},
    )
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        return self._run(services.cancel_order)

    @extend_schema(
        summary="Receive goods for a purchase order",
        description="Allowed when the order is APPROVED or PARTIALLY_RECEIVED. Increases stock "
        "in the order's warehouse and creates PURCHASE_RECEIPT movements that reference the "
        "receipt. Without `items`, everything outstanding is received. The order becomes "
        "RECEIVED when every line is complete, otherwise PARTIALLY_RECEIVED. Send an "
        "`Idempotency-Key` to make retries safe. Errors: 400 `exceeds_outstanding`, "
        "`product_not_on_order`; 409 `invalid_state`. Roles: OWNER, ADMIN, MANAGER, OPERATOR.",
        parameters=[IDEMPOTENCY_HEADER],
        request=PurchaseReceiveSerializer,
        responses={200: PurchaseOrderSerializer, 409: ErrorResponseSerializer, **ERRORS},
        examples=[
            OpenApiExample(
                "Partial receive",
                value={"items": [{"product": 10, "quantity": "40.000"}], "note": "First delivery"},
                request_only=True,
            ),
            OpenApiExample("Receive everything outstanding", value={}, request_only=True),
        ],
    )
    @action(detail=True, methods=["post"])
    def receive(self, request, pk=None):
        key = request.headers.get("Idempotency-Key", "").strip() or None
        if key and len(key) > 64:
            raise InvalidOperationError(
                "The Idempotency-Key header can have at most 64 characters.",
                code="invalid_idempotency_key",
            )
        order = self.get_object()
        serializer = PurchaseReceiveSerializer(
            data=request.data, context=self.get_serializer_context()
        )
        serializer.is_valid(raise_exception=True)
        order = services.receive_order(
            order=order,
            user=request.user,
            items=serializer.validated_data.get("items"),
            note=serializer.validated_data["note"],
            idempotency_key=key,
        )
        return self._respond(order)
