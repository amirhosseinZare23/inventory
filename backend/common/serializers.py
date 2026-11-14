"""Serializer helpers shared by every tenant-owned resource."""

from rest_framework import serializers


def _has_organization_field(model) -> bool:
    return any(f.name == "organization" for f in model._meta.get_fields())


class OrganizationScopedSerializerMixin:
    """Restricts every related-object field to the organization of the request.

    Without this, a client could send the ID of a category that belongs to another
    organization, and the product would be linked across tenants. With it, such an ID
    fails validation with the code `does_not_exist`, exactly like an unknown ID.
    """

    def get_fields(self):
        fields = super().get_fields()
        organization = self.context.get("organization")
        for field in fields.values():
            relation = (
                field.child_relation if isinstance(field, serializers.ManyRelatedField) else field
            )
            if not isinstance(relation, serializers.PrimaryKeyRelatedField):
                continue
            if relation.read_only or relation.queryset is None:
                continue
            if _has_organization_field(relation.queryset.model):
                if organization is None:
                    relation.queryset = relation.queryset.none()
                else:
                    relation.queryset = relation.queryset.filter(organization=organization)
        return fields
