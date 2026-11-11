"""Shared OpenAPI helpers used by many views."""

from rest_framework import serializers


class ErrorBodySerializer(serializers.Serializer):
    code = serializers.CharField(help_text="Stable error code, translated by the frontend.")
    message = serializers.CharField(help_text="English description for developers.")
    details = serializers.DictField(help_text="Extra data, for example field errors.")


class ErrorResponseSerializer(serializers.Serializer):
    """The format of every error response of the API."""

    error = ErrorBodySerializer()
