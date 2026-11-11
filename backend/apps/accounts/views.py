from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from apps.accounts.serializers import (
    MeSerializer,
    PasswordChangeSerializer,
    RegisterSerializer,
    UserSerializer,
)
from apps.accounts.services import change_password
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


@extend_schema(
    tags=["Auth"],
    summary="Log in and obtain tokens",
    description="Returns a short-lived `access` token (15 minutes) and a `refresh` token "
    "(7 days). Send the access token as `Authorization: Bearer <access>`.",
    auth=[],
    responses={401: ErrorResponseSerializer},
)
class TokenView(TokenObtainPairView):
    pass


@extend_schema(
    tags=["Auth"],
    summary="Refresh the access token",
    description="Returns a new access token and a new refresh token. The refresh token "
    "that was sent is blacklisted and cannot be used again.",
    auth=[],
    responses={401: ErrorResponseSerializer},
)
class TokenRefresh(TokenRefreshView):
    pass


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Auth"],
        summary="Log out",
        description="Blacklists the given refresh token so it cannot create new access "
        "tokens. The current access token stays valid until it expires.",
        request=LogoutSerializer,
        responses={204: None, 400: ErrorResponseSerializer, 401: ErrorResponseSerializer},
    )
    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            token = RefreshToken(serializer.validated_data["refresh"])
            if str(token.get("user_id")) != str(request.user.pk):
                raise TokenError("Token belongs to another user.")
            token.blacklist()
        except TokenError as exc:
            raise serializers.ValidationError(
                {"refresh": [serializers.ErrorDetail(str(exc), code="invalid_token")]}
            ) from exc
        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema(tags=["Users"])
class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = MeSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return self.request.user

    @extend_schema(
        summary="Get the current user", responses={200: MeSerializer, 401: ErrorResponseSerializer}
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(
        summary="Update the current user",
        description="Only `full_name` and `preferred_language` (`fa` or `en`) can be changed.",
        responses={200: MeSerializer, 400: ErrorResponseSerializer, 401: ErrorResponseSerializer},
    )
    def patch(self, request, *args, **kwargs):
        return super().patch(request, *args, **kwargs)


class PasswordChangeView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Auth"],
        summary="Change the password",
        description="Requires the current password. All refresh tokens of the user are "
        "blacklisted, so every session must log in again.",
        request=PasswordChangeSerializer,
        responses={204: None, 400: ErrorResponseSerializer, 401: ErrorResponseSerializer},
    )
    def post(self, request):
        serializer = PasswordChangeSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        change_password(user=request.user, new_password=serializer.validated_data["new_password"])
        return Response(status=status.HTTP_204_NO_CONTENT)
