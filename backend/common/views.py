from django.db import connection
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


def _database_status() -> str:
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return "ok"
    except Exception:  # noqa: BLE001 - any failure means the database is unavailable
        return "error"


class HealthSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["ok", "error"])
    database = serializers.ChoiceField(choices=["ok", "error"])


class HealthView(APIView):
    """Liveness and dependency check used by Docker and the load balancer."""

    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(
        tags=["System"],
        summary="Check service health",
        description="Returns `ok` when the API and its database are reachable. "
        "Returns 503 when a dependency is down.",
        auth=[],
        responses={200: HealthSerializer, 503: HealthSerializer},
    )
    def get(self, request):
        database = _database_status()
        overall = "ok" if database == "ok" else "error"
        http_status = 200 if overall == "ok" else 503
        return Response({"status": overall, "database": database}, status=http_status)
