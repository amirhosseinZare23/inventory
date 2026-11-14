"""URLs used only by tests of the shared error handling."""

from django.urls import include, path
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from common.exceptions import BusinessError


class _InputSerializer(serializers.Serializer):
    quantity = serializers.IntegerField(min_value=1)


class ValidationView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = _InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.data)


class BusinessErrorView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        raise BusinessError("Something is not allowed.", code="test_rule", details={"limit": 5})


class ProtectedView(APIView):
    def get(self, request):
        return Response({"ok": True})


urlpatterns = [
    path("test/validation/", ValidationView.as_view()),
    path("test/business/", BusinessErrorView.as_view()),
    path("test/protected/", ProtectedView.as_view()),
    path("", include("config.urls")),
]
