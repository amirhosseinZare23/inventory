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
            if isinstance(field, serializers.BooleanField) and not field.required:
                # DRF reads a boolean that is missing from an HTML form body as False. For
                # optional fields that would, for example, create every product as inactive.
                # Treat "missing" as "not sent" so the model default applies.
                field.default_empty_html = serializers.empty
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

    @property
    def organization(self):
        return self.context.get("organization")

    def ensure_unique_in_organization(self, model, field: str, value, *, lookup="exact", **extra):
        """Raise a `unique` validation error if another row of this organization already
        uses `value`. The database constraint stays as the final guard."""
        if value in (None, ""):
            return value
        queryset = model.objects.filter(
            organization=self.organization, **{f"{field}__{lookup}": value}, **extra
        )
        if self.instance is not None:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise serializers.ValidationError(
                "This value is already used in this organization.", code="unique"
            )
        return value


class OrganizationScopedModelSerializer(
    OrganizationScopedSerializerMixin, serializers.ModelSerializer
):
    pass
