from django.urls import path
from rest_framework.routers import DefaultRouter

from apps.products import views

router = DefaultRouter()
router.include_root_view = False
router.register("categories", views.CategoryViewSet, basename="category")
router.register("units", views.UnitViewSet, basename="unit")
router.register("products", views.ProductViewSet, basename="product")

urlpatterns = [
    path("products/import/", views.ProductImportCreateView.as_view(), name="product-import"),
    path(
        "products/import/<int:pk>/",
        views.ProductImportDetailView.as_view(),
        name="product-import-detail",
    ),
    *router.urls,
]
