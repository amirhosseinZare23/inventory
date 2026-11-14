from django.db.models import ProtectedError
from drf_spectacular.utils import extend_schema, extend_schema_view

from apps.products import services
from apps.products.filters import ProductFilter
from apps.products.models import Category, Unit
from apps.products.selectors import product_list
from apps.products.serializers import CategorySerializer, ProductSerializer, UnitSerializer
from common.exceptions import InUseError
from common.permissions import MANAGER_UP, read_any_write
from common.schema import ErrorResponseSerializer, crud_schema
from common.tenancy import OrganizationScopedViewSet, SoftDeleteMixin


@extend_schema_view(
    **crud_schema("category", CategorySerializer, write_roles="OWNER, ADMIN, MANAGER")
)
@extend_schema(tags=["Categories"])
class CategoryViewSet(SoftDeleteMixin, OrganizationScopedViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    role_map = read_any_write(MANAGER_UP)
    filterset_fields = {"parent": ["exact", "isnull"], "is_active": ["exact"]}
    search_fields = ["name"]
    ordering_fields = ["name", "created_at"]
    ordering = ["name"]


unit_schema = crud_schema("unit", UnitSerializer, write_roles="OWNER, ADMIN, MANAGER")
unit_schema["destroy"] = extend_schema(
    summary="Delete a unit",
    description="Units have no active flag and are deleted for real. A unit used by a "
    "product cannot be deleted (409 `in_use`). Roles: OWNER, ADMIN, MANAGER.",
    responses={
        204: None,
        403: ErrorResponseSerializer,
        404: ErrorResponseSerializer,
        409: ErrorResponseSerializer,
    },
)


@extend_schema_view(**unit_schema)
@extend_schema(tags=["Units"])
class UnitViewSet(OrganizationScopedViewSet):
    queryset = Unit.objects.all()
    serializer_class = UnitSerializer
    role_map = read_any_write(MANAGER_UP)
    search_fields = ["name", "symbol"]
    ordering_fields = ["name"]
    ordering = ["name"]

    def perform_destroy(self, instance):
        try:
            instance.delete()
        except ProtectedError as exc:
            raise InUseError() from exc


@extend_schema_view(
    **crud_schema("product", ProductSerializer, write_roles="OWNER, ADMIN, MANAGER")
)
@extend_schema(tags=["Products"])
class ProductViewSet(OrganizationScopedViewSet):
    queryset = product_list()
    serializer_class = ProductSerializer
    role_map = read_any_write(MANAGER_UP)
    filterset_class = ProductFilter
    search_fields = ["name", "sku", "barcode"]
    ordering_fields = ["name", "sku", "selling_price", "created_at"]
    ordering = ["name"]

    # Writes go through the product services so they are recorded in the audit log.
    def perform_create(self, serializer):
        serializer.instance = services.create_product(
            organization=self.request.organization,
            user=self.request.user,
            **serializer.validated_data,
        )

    def perform_update(self, serializer):
        serializer.instance = services.update_product(
            product=serializer.instance, user=self.request.user, **serializer.validated_data
        )

    def perform_destroy(self, instance):
        services.deactivate_product(product=instance, user=self.request.user)
