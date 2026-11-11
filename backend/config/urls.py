from django.contrib import admin
from django.urls import include, path

from common.views import HealthView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", HealthView.as_view(), name="health"),
    path("api/v1/", include("config.api_urls")),
]
