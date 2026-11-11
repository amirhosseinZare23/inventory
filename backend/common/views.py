from django.db import connection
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


class HealthView(APIView):
    """Liveness and dependency check used by Docker and the load balancer."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        database = _database_status()
        overall = "ok" if database == "ok" else "error"
        http_status = 200 if overall == "ok" else 503
        return Response({"status": overall, "database": database}, status=http_status)
