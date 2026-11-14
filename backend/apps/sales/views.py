from drf_spectacular.utils import OpenApiExample, extend_schema, extend_schema_view
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.sales import services
from apps.sales.filters import SalesOrderFilter
from apps.sales.selectors import sales_order_list
from apps.sales.serializers import SalesOrderSerializer, SalesOrderWriteSerializer
from apps.sales.services import create_sales_order, update_sales_order
from common.permissions import ANY_MEMBER, MANAGER_UP, OPERATOR_UP
from common.schema import ErrorResponseSerializer
from common.tenancy import OrganizationScopedMixin

ERRORS = {
    400: ErrorResponseSerializer,
    401: ErrorResponseSerializer,
    403: ErrorResponseSerializer,
    404: ErrorResponseSerializer,
}


@extend_schema_view(
    list=extend_schema(summary="List sales orders"),
    retrieve=extend_schema(
        summary="Get a sales order", responses={200: SalesOrderSerializer, **ERRORS}
    ),
    create=extend_schema(
        summary="Create a sales order",
        description="Creates a DRAFT order. `unit_price` defaults to the product's selling price "
        "and is stored on the line. Does not change stock. Roles: OWNER, ADMIN, MANAGER, OPERATOR.",
        request=SalesOrderWriteSerializer,
        responses={201: SalesOrderSerializer, **ERRORS},
        examples=[
            OpenApiExample(
                "Sell 10 bearings",
                value={"customer": 3, "warehouse": 1, "items": [{"product": 10, "quantity": "10"}]},
                request_only=True,
            )
        ],
    ),
    partial_update=extend_schema(
        summary="Update a draft sales order",
        description="Only DRAFT orders can be changed. Sending `items` replaces all lines.",
        request=SalesOrderWriteSerializer,
        responses={200: SalesOrderSerializer, 409: ErrorResponseSerializer, **ERRORS},
    ),
)
@extend_schema(tags=["Sales"])
class SalesOrderViewSet(
    OrganizationScopedMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    queryset = sales_order_list()
    serializer_class = SalesOrderSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]
    role_map = {
        "default": ANY_MEMBER,
        "create": OPERATOR_UP,
        "partial_update": OPERATOR_UP,
        "confirm": MANAGER_UP,
        "cancel": MANAGER_UP,
        "dispatch_goods": OPERATOR_UP,
    }
    filterset_class = SalesOrderFilter
    search_fields = ["number", "customer__name"]
    ordering_fields = ["created_at", "number"]
    lookup_value_regex = r"\d+"

    def get_serializer_class(self):
        if self.action in ("create", "partial_update"):
            return SalesOrderWriteSerializer
        return SalesOrderSerializer

    def _respond(self, order, http_status=status.HTTP_200_OK):
        fresh = self.get_queryset().get(pk=order.pk)
        return Response(SalesOrderSerializer(fresh).data, status=http_status)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = create_sales_order(
            organization=request.organization, user=request.user, **serializer.validated_data
        )
        return self._respond(order, status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        order = self.get_object()
        serializer = self.get_serializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        order = update_sales_order(order=order, **serializer.validated_data)
        return self._respond(order)

    def _run(self, service):
        order = service(order=self.get_object(), user=self.request.user)
        return self._respond(order)

    @extend_schema(
        summary="Confirm a sales order",
        description="DRAFT -> CONFIRMED. Checks that every line is available in the order's "
        "warehouse; otherwise 409 `insufficient_stock` with one entry per short product in "
        "`details.items`. Stock is not reserved. Roles: OWNER, ADMIN, MANAGER.",
        request=None,
        responses={200: SalesOrderSerializer, 409: ErrorResponseSerializer, **ERRORS},
    )
    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        return self._run(services.confirm_order)

    @extend_schema(
        summary="Cancel a sales order",
        description="DRAFT or CONFIRMED -> CANCELLED. Roles: OWNER, ADMIN, MANAGER.",
        request=None,
        responses={200: SalesOrderSerializer, 409: ErrorResponseSerializer, **ERRORS},
    )
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        return self._run(services.cancel_order)

    @extend_schema(
        summary="Dispatch a sales order",
        description="CONFIRMED -> DISPATCHED. Decreases stock in the order's warehouse and "
        "creates SALE_DISPATCH movements that reference the order. If any line is short, "
        "nothing is dispatched (409 `insufficient_stock`). Dispatching twice gives 409 "
        "`invalid_state`. Roles: OWNER, ADMIN, MANAGER, OPERATOR.",
        request=None,
        responses={200: SalesOrderSerializer, 409: ErrorResponseSerializer, **ERRORS},
    )
    # The method must not be called `dispatch`: that name would replace APIView.dispatch(),
    # which runs every request through authentication, permissions and the handler.
    @action(detail=True, methods=["post"], url_path="dispatch")
    def dispatch_goods(self, request, pk=None):
        return self._run(services.dispatch_order)
