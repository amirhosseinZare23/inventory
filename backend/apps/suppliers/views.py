from drf_spectacular.utils import extend_schema, extend_schema_view

from apps.suppliers.models import Supplier
from apps.suppliers.serializers import SupplierSerializer
from common.permissions import MANAGER_UP, read_any_write
from common.schema import crud_schema
from common.tenancy import OrganizationScopedViewSet, SoftDeleteMixin


@extend_schema_view(
    **crud_schema("supplier", SupplierSerializer, write_roles="OWNER, ADMIN, MANAGER")
)
@extend_schema(tags=["Suppliers"])
class SupplierViewSet(SoftDeleteMixin, OrganizationScopedViewSet):
    queryset = Supplier.objects.all()
    serializer_class = SupplierSerializer
    role_map = read_any_write(MANAGER_UP)
    filterset_fields = ["is_active"]
    search_fields = ["name", "email", "phone"]
    ordering_fields = ["name", "created_at"]
    ordering = ["name"]
