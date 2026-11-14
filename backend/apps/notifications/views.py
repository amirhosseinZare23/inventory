import django_filters
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.notifications.models import Notification
from apps.notifications.serializers import NotificationSerializer, UnreadCountSerializer
from apps.notifications.services import mark_all_read, mark_read
from common.permissions import ANY_MEMBER
from common.schema import ErrorResponseSerializer
from common.tenancy import OrganizationScopedMixin

ERRORS = {401: ErrorResponseSerializer, 403: ErrorResponseSerializer}


class NotificationFilter(django_filters.FilterSet):
    unread = django_filters.BooleanFilter(
        field_name="read_at", lookup_expr="isnull", label="Only unread"
    )

    class Meta:
        model = Notification
        fields = ["unread", "type"]


@extend_schema_view(
    list=extend_schema(
        summary="List my notifications",
        description="Only the current user's notifications in the selected organization.",
        responses={200: NotificationSerializer, **ERRORS},
    ),
)
@extend_schema(tags=["Notifications"])
class NotificationViewSet(OrganizationScopedMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    queryset = Notification.objects.all()
    serializer_class = NotificationSerializer
    role_map = {"default": ANY_MEMBER}
    filterset_class = NotificationFilter
    ordering_fields = ["created_at"]
    lookup_value_regex = r"\d+"

    def get_queryset(self):
        queryset = super().get_queryset()
        if getattr(self, "swagger_fake_view", False):
            return queryset
        return queryset.filter(recipient=self.request.user).order_by("-created_at", "-id")

    @extend_schema(
        summary="Count my unread notifications", responses={200: UnreadCountSerializer, **ERRORS}
    )
    @action(detail=False, methods=["get"], url_path="unread-count")
    def unread_count(self, request):
        return Response({"count": self.get_queryset().filter(read_at__isnull=True).count()})

    @extend_schema(
        summary="Mark a notification as read",
        request=None,
        responses={200: NotificationSerializer, 404: ErrorResponseSerializer, **ERRORS},
    )
    @action(detail=True, methods=["post"])
    def read(self, request, pk=None):
        return Response(NotificationSerializer(mark_read(notification=self.get_object())).data)

    @extend_schema(
        summary="Mark all my notifications as read", request=None, responses={204: None, **ERRORS}
    )
    @action(detail=False, methods=["post"], url_path="read-all")
    def read_all(self, request):
        mark_all_read(organization=request.organization, user=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)
