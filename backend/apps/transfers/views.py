from drf_spectacular.utils import OpenApiExample, extend_schema, extend_schema_view
from rest_framework import mixins, status, viewsets
from rest_framework.response import Response

from apps.transfers.filters import TransferFilter
from apps.transfers.selectors import transfer_list
from apps.transfers.serializers import StockTransferSerializer, StockTransferWriteSerializer
from apps.transfers.services import create_transfer, update_transfer
from common.permissions import ANY_MEMBER, OPERATOR_UP
from common.schema import ErrorResponseSerializer
from common.tenancy import OrganizationScopedMixin

ERRORS = {
    400: ErrorResponseSerializer,
    401: ErrorResponseSerializer,
    403: ErrorResponseSerializer,
    404: ErrorResponseSerializer,
}


@extend_schema_view(
    list=extend_schema(summary="List stock transfers"),
    retrieve=extend_schema(
        summary="Get a stock transfer", responses={200: StockTransferSerializer, **ERRORS}
    ),
    create=extend_schema(
        summary="Create a stock transfer",
        description="Creates a DRAFT transfer between two different warehouses (400 "
        "`same_warehouse` otherwise). Does not change stock. Roles: OWNER, ADMIN, MANAGER, "
        "OPERATOR.",
        request=StockTransferWriteSerializer,
        responses={201: StockTransferSerializer, **ERRORS},
        examples=[
            OpenApiExample(
                "Move 20 bearings",
                value={"source": 1, "destination": 2, "items": [{"product": 10, "quantity": "20"}]},
                request_only=True,
            )
        ],
    ),
    partial_update=extend_schema(
        summary="Update a draft stock transfer",
        description="Only DRAFT transfers can be changed. Sending `items` replaces all lines.",
        request=StockTransferWriteSerializer,
        responses={200: StockTransferSerializer, 409: ErrorResponseSerializer, **ERRORS},
    ),
)
@extend_schema(tags=["Transfers"])
class StockTransferViewSet(
    OrganizationScopedMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    queryset = transfer_list()
    serializer_class = StockTransferSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]
    role_map = {"default": ANY_MEMBER, "create": OPERATOR_UP, "partial_update": OPERATOR_UP}
    filterset_class = TransferFilter
    search_fields = ["number"]
    ordering_fields = ["created_at", "number"]
    lookup_value_regex = r"\d+"

    def get_serializer_class(self):
        if self.action in ("create", "partial_update"):
            return StockTransferWriteSerializer
        return StockTransferSerializer

    def _respond(self, transfer, http_status=status.HTTP_200_OK):
        fresh = self.get_queryset().get(pk=transfer.pk)
        return Response(StockTransferSerializer(fresh).data, status=http_status)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        transfer = create_transfer(
            organization=request.organization, user=request.user, **serializer.validated_data
        )
        return self._respond(transfer, status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        transfer = self.get_object()
        context = {**self.get_serializer_context(), "instance": transfer}
        serializer = StockTransferWriteSerializer(data=request.data, partial=True, context=context)
        serializer.is_valid(raise_exception=True)
        transfer = update_transfer(transfer=transfer, **serializer.validated_data)
        return self._respond(transfer)
