"""A reusable contract for organization-scoped CRUD endpoints.

Subclass `TenantCrudContract` in an app's tests and set the attributes. pytest then runs
every test below for that resource:

    class TestWarehouseCrud(TenantCrudContract):
        url = "/api/v1/warehouses/"
        write_role = Role.ADMIN
        denied_write_role = Role.MANAGER

        def make(self, organization):
            return WarehouseFactory(organization=organization)

        def create_payload(self, organization):
            return {"name": "Main", "code": "WH-1"}

        update_payload = {"name": "Renamed"}
"""

import pytest
from rest_framework.test import APIClient

from apps.organizations.models import Role


@pytest.mark.django_db
class TenantCrudContract:
    url: str
    write_role = Role.MANAGER
    denied_write_role = Role.VIEWER
    soft_delete = True
    update_payload: dict = {}

    def make(self, organization):
        raise NotImplementedError

    def create_payload(self, organization):
        raise NotImplementedError

    def detail(self, obj):
        return f"{self.url}{obj.pk}/"

    def test_list_returns_only_current_organization(
        self, org_client, organization, other_organization
    ):
        mine = self.make(organization)
        self.make(other_organization)

        response = org_client(Role.VIEWER).get(self.url)

        assert response.status_code == 200
        assert [row["id"] for row in response.json()["results"]] == [mine.pk]

    def test_create_sets_organization_from_header(
        self, org_client, organization, other_organization
    ):
        payload = {**self.create_payload(organization), "organization": other_organization.pk}

        response = org_client(self.write_role).post(self.url, payload, format="json")

        assert response.status_code == 201, response.content
        model = type(self.make(organization))
        assert model.objects.get(pk=response.json()["id"]).organization_id == organization.pk

    def test_other_organization_object_returns_404(self, org_client, other_organization):
        foreign = self.make(other_organization)
        client = org_client(Role.OWNER)

        assert client.get(self.detail(foreign)).status_code == 404
        assert (
            client.patch(self.detail(foreign), self.update_payload, format="json").status_code
            == 404
        )
        assert client.delete(self.detail(foreign)).status_code == 404

    def test_viewer_can_read(self, org_client, organization):
        obj = self.make(organization)

        assert org_client(Role.VIEWER).get(self.detail(obj)).status_code == 200

    def test_denied_role_cannot_write(self, org_client, organization):
        obj = self.make(organization)
        client = org_client(self.denied_write_role)

        assert (
            client.post(self.url, self.create_payload(organization), format="json").status_code
            == 403
        )
        assert client.patch(self.detail(obj), self.update_payload, format="json").status_code == 403
        assert client.delete(self.detail(obj)).status_code == 403

    def test_write_role_can_update(self, org_client, organization):
        obj = self.make(organization)

        response = org_client(self.write_role).patch(
            self.detail(obj), self.update_payload, format="json"
        )

        assert response.status_code == 200, response.content

    def test_unauthenticated_request_returns_401(self, organization):
        client = APIClient()
        client.credentials(HTTP_X_ORGANIZATION_ID=str(organization.pk))

        assert client.get(self.url).status_code == 401

    def test_delete_deactivates_instead_of_removing(self, org_client, organization):
        if not self.soft_delete:
            pytest.skip("This resource is deleted for real.")
        obj = self.make(organization)

        response = org_client(self.write_role).delete(self.detail(obj))

        assert response.status_code == 204
        obj.refresh_from_db()
        assert obj.is_active is False
