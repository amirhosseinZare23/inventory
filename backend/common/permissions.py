"""Role-based permissions inside an organization.

A view declares which roles may run each action with a `role_map`:

    role_map = {
        "default": ANY_MEMBER,        # used when the action is not listed
        "create": MANAGER_UP,
        "partial_update": MANAGER_UP,
        "destroy": MANAGER_UP,
    }

Keys are ViewSet action names (`list`, `create`, `receive`, ...) or, for plain APIViews,
lower-case HTTP methods (`get`, `post`). A view without a `role_map` is denied.
"""

from rest_framework.permissions import BasePermission

from apps.organizations.models import Role

OWNER = frozenset({Role.OWNER})
ADMIN_UP = frozenset({Role.OWNER, Role.ADMIN})
MANAGER_UP = ADMIN_UP | {Role.MANAGER}
OPERATOR_UP = MANAGER_UP | {Role.OPERATOR}
ANY_MEMBER = OPERATOR_UP | {Role.VIEWER}
REPORT_ROLES = MANAGER_UP | {Role.VIEWER}


def read_any_write(roles):
    """Everyone in the organization may read; only `roles` may create, update or delete."""
    return {
        "default": ANY_MEMBER,
        "create": roles,
        "update": roles,
        "partial_update": roles,
        "destroy": roles,
    }


def allowed_roles(view, request):
    role_map = getattr(view, "role_map", None)
    if not role_map:
        return frozenset()
    action = getattr(view, "action", None) or request.method.lower()
    return role_map.get(action, role_map.get("default", frozenset()))


class OrganizationRolePermission(BasePermission):
    """Resolves the organization of the request and checks the member's role."""

    def has_permission(self, request, view):
        # Imported here to avoid a circular import (tenancy imports permissions).
        from common.tenancy import resolve_membership

        if not hasattr(request, "membership"):
            membership = resolve_membership(request)
            request.membership = membership
            request.organization = membership.organization
        return request.membership.role in allowed_roles(view, request)
