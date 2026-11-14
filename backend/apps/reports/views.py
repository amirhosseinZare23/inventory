from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.reports import selectors
from apps.reports.models import ReportExport
from apps.reports.serializers import (
    DashboardSerializer,
    MovementReportSerializer,
    PurchaseReportSerializer,
    ReportExportRequestSerializer,
    ReportExportSerializer,
    ReportQuerySerializer,
    SalesReportSerializer,
    ValuationReportSerializer,
)
from apps.reports.services import request_export
from common.cache import org_key, safe_get, safe_set
from common.permissions import ANY_MEMBER, REPORT_ROLES
from common.schema import ErrorResponseSerializer
from common.tenancy import OrganizationScopedMixin

ERRORS = {400: ErrorResponseSerializer, 401: ErrorResponseSerializer, 403: ErrorResponseSerializer}
DATE_FROM = OpenApiParameter("date_from", str, description="YYYY-MM-DD, inclusive")
DATE_TO = OpenApiParameter("date_to", str, description="YYYY-MM-DD, inclusive")
WAREHOUSE = OpenApiParameter("warehouse", int, description="Limit to one warehouse")


class ReportView(OrganizationScopedMixin, APIView):
    """Base for reports: organization scoping, report roles and query validation."""

    role_map = {"default": REPORT_ROLES}

    def query(self, request) -> dict:
        serializer = ReportQuerySerializer(
            data=request.query_params, context={"organization": request.organization}
        )
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data


class InventoryValuationView(ReportView):
    @extend_schema(
        tags=["Reports"],
        summary="Inventory valuation",
        description="Stock value per product and per warehouse, and the total. Value = "
        "quantity x the product's current purchase price. Roles: OWNER, ADMIN, MANAGER, VIEWER.",
        parameters=[WAREHOUSE],
        responses={200: ValuationReportSerializer, **ERRORS},
    )
    def get(self, request):
        params = self.query(request)
        return Response(
            selectors.inventory_valuation(
                organization=request.organization, warehouse=params.get("warehouse")
            )
        )


class StockMovementReportView(ReportView):
    @extend_schema(
        tags=["Reports"],
        summary="Stock movement report",
        description="Quantity in, out and net per product for a date range. "
        "Roles: OWNER, ADMIN, MANAGER, VIEWER.",
        parameters=[DATE_FROM, DATE_TO, WAREHOUSE],
        responses={200: MovementReportSerializer, **ERRORS},
    )
    def get(self, request):
        params = self.query(request)
        return Response(
            selectors.stock_movement_report(organization=request.organization, **params)
        )


class PurchaseReportView(ReportView):
    @extend_schema(
        tags=["Reports"],
        summary="Purchase report",
        description="Received value and number of orders per supplier, and the 10 most "
        "purchased products, counting only goods received in the date range. "
        "Roles: OWNER, ADMIN, MANAGER, VIEWER.",
        parameters=[DATE_FROM, DATE_TO, WAREHOUSE],
        responses={200: PurchaseReportSerializer, **ERRORS},
    )
    def get(self, request):
        return Response(
            selectors.purchase_report(organization=request.organization, **self.query(request))
        )


class SalesReportView(ReportView):
    @extend_schema(
        tags=["Reports"],
        summary="Sales report",
        description="Dispatched value and number of orders per customer, and the 10 most sold "
        "products, counting only orders dispatched in the date range. "
        "Roles: OWNER, ADMIN, MANAGER, VIEWER.",
        parameters=[DATE_FROM, DATE_TO, WAREHOUSE],
        responses={200: SalesReportSerializer, **ERRORS},
    )
    def get(self, request):
        return Response(
            selectors.sales_report(organization=request.organization, **self.query(request))
        )


class ReportExportCreateView(ReportView):
    @extend_schema(
        tags=["Reports"],
        summary="Start an Excel export",
        description="Stores the request and returns 202 immediately. A background worker builds "
        "the file and sends an EXPORT_READY notification. Poll the export until `status` is "
        "DONE, then download `file_url`. Roles: OWNER, ADMIN, MANAGER, VIEWER.",
        request=ReportExportRequestSerializer,
        responses={202: ReportExportSerializer, **ERRORS},
    )
    def post(self, request):
        serializer = ReportExportRequestSerializer(
            data=request.data, context={"organization": request.organization}
        )
        serializer.is_valid(raise_exception=True)
        export = request_export(
            organization=request.organization,
            user=request.user,
            report=serializer.validated_data["report"],
            filters=serializer.to_filters(),
        )
        data = ReportExportSerializer(export, context={"request": request}).data
        return Response(data, status=status.HTTP_202_ACCEPTED)


class ReportExportDetailView(ReportView):
    @extend_schema(
        tags=["Reports"],
        summary="Get an export",
        responses={200: ReportExportSerializer, 404: ErrorResponseSerializer, **ERRORS},
    )
    def get(self, request, pk):
        export = get_object_or_404(ReportExport, pk=pk, organization=request.organization)
        return Response(ReportExportSerializer(export, context={"request": request}).data)


DASHBOARD_TTL = 60  # seconds


class DashboardView(ReportView):
    role_map = {"default": ANY_MEMBER}

    @extend_schema(
        tags=["Reports"],
        summary="Dashboard summary",
        description="Key numbers of the organization. Cached for 60 seconds, so values can be "
        "up to a minute old. Every member may read it.",
        responses={
            200: DashboardSerializer,
            401: ErrorResponseSerializer,
            403: ErrorResponseSerializer,
        },
    )
    def get(self, request):
        key = org_key(request.organization.pk, "dashboard")
        data = safe_get(key)
        if data is None:
            data = selectors.dashboard_summary(organization=request.organization)
            safe_set(key, data, DASHBOARD_TTL)
        return Response(data)
