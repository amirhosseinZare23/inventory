from drf_spectacular.utils import extend_schema
from rest_framework import generics
from rest_framework.permissions import AllowAny

from apps.accounts.serializers import RegisterSerializer, UserSerializer
from common.schema import ErrorResponseSerializer


@extend_schema(
    tags=["Auth"],
    summary="Register a new user",
    description="Creates an active user. Registration does not log in; call the token "
    "endpoint next.",
    auth=[],
    request=RegisterSerializer,
    responses={201: UserSerializer, 400: ErrorResponseSerializer},
)
class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]
    authentication_classes = []
