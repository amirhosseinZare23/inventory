from drf_spectacular.utils import extend_schema, extend_schema_view

from apps.warehouses.models import Warehouse
from apps.warehouses.serializers import WarehouseSerializer
from common.permissions import ADMIN_UP, read_any_write
from common.schema import crud_schema
from common.tenancy import OrganizationScopedViewSet, SoftDeleteMixin


@extend_schema_view(**crud_schema("warehouse", WarehouseSerializer, write_roles="OWNER, ADMIN"))
@extend_schema(tags=["Warehouses"])
class WarehouseViewSet(SoftDeleteMixin, OrganizationScopedViewSet):
    queryset = Warehouse.objects.select_related("manager")
    serializer_class = WarehouseSerializer
    role_map = read_any_write(ADMIN_UP)
    filterset_fields = ["is_active"]
    search_fields = ["name", "code"]
    ordering_fields = ["name", "code", "created_at"]
    ordering = ["name"]
