# API Documentation (Swagger / OpenAPI)

The API is documented with [drf-spectacular](https://drf-spectacular.readthedocs.io/). It reads the views and serializers and generates an OpenAPI 3 schema. Swagger UI and ReDoc render that schema.

Documentation is not a separate task at the end. Every commit that adds or changes an endpoint also documents it, and a check fails the commit if the schema has warnings.

## 1. URLs

| URL | Purpose |
|---|---|
| `/api/schema/` | The raw OpenAPI schema (YAML) |
| `/api/docs/` | Swagger UI: interactive, lets you call endpoints |
| `/api/redoc/` | ReDoc: read-only reference layout |

Through Nginx these are `http://localhost:8080/api/docs/` and so on.

## 2. Configuration (set up in commit 1.7)

Packages: `drf-spectacular` and `drf-spectacular-sidecar`. The sidecar package serves the Swagger UI and ReDoc assets from your own server, so the documentation works without access to an external CDN.

```python
# config/settings/base.py
REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    # other settings
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Inventory Management API",
    "DESCRIPTION": "Multi-tenant inventory management backend.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SCHEMA_PATH_PREFIX": r"/api/v1",
    "COMPONENT_SPLIT_REQUEST": True,
    "SWAGGER_UI_DIST": "SIDECAR",
    "SWAGGER_UI_FAVICON_HREF": "SIDECAR",
    "REDOC_DIST": "SIDECAR",
    "SWAGGER_UI_SETTINGS": {"persistAuthorization": True},
    "TAGS": [
        {"name": "Auth", "description": "Registration, tokens, passwords"},
        {"name": "Users", "description": "Current user profile"},
        # one entry per module, added by the commit that adds the module
    ],
}
```

Add `drf_spectacular` and `drf_spectacular_sidecar` to `INSTALLED_APPS`.

```python
# config/urls.py
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView

urlpatterns = [
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
]
```

## 3. What every endpoint must have

| Item | How |
|---|---|
| Tag | `@extend_schema(tags=["Products"])` on the view, or `@extend_schema_view` on a ViewSet |
| Summary | Short sentence, imperative: "Create a product" |
| Description | Only when there is a rule worth stating: allowed statuses, side effects, required role |
| Request body | The input serializer |
| Success response | The output serializer and the right status code |
| Error responses | Every business error the endpoint can return |
| Query parameters | Automatic for django-filter; use `OpenApiParameter` for manual ones |
| Example | At least one `OpenApiExample` for each custom action (`receive`, `dispatch`, `adjustments`) |

Example for a ViewSet:

```python
@extend_schema_view(
    list=extend_schema(summary="List products"),
    create=extend_schema(summary="Create a product"),
    retrieve=extend_schema(summary="Get a product"),
    partial_update=extend_schema(summary="Update a product"),
    destroy=extend_schema(summary="Deactivate a product", responses={204: None}),
)
@extend_schema(tags=["Products"])
class ProductViewSet(OrganizationScopedViewSet):
    ...
```

Example for a custom action:

```python
@extend_schema(
    summary="Receive goods for a purchase order",
    description="Allowed when the order is APPROVED or PARTIALLY_RECEIVED. "
                "Increases stock and creates PURCHASE_RECEIPT movements. Roles: operator and above.",
    request=PurchaseReceiveSerializer,
    responses={
        200: PurchaseOrderSerializer,
        400: ErrorResponseSerializer,
        409: ErrorResponseSerializer,
    },
    examples=[
        OpenApiExample(
            "Partial receive",
            value={"items": [{"product": 10, "quantity": "40.000"}], "note": "First delivery"},
            request_only=True,
        )
    ],
)
@action(detail=True, methods=["post"])
def receive(self, request, pk=None):
    ...
```

## 4. Shared helpers (`common/schema.py`)

Created in commit 1.7 and extended later.

- `ErrorResponseSerializer`: describes the error format `{"error": {"code", "message", "details"}}` so every error response in the schema points to one component.
- `ORGANIZATION_HEADER`: an `OpenApiParameter` for `X-Organization-ID` (header, required, integer). Added in commit 3.3. The organization-scoped base viewset attaches it to all its operations, so Swagger UI shows an input box for it on every tenant endpoint.
- `IDEMPOTENCY_HEADER`: an `OpenApiParameter` for the optional `Idempotency-Key` header. Added in commit 5.3.

## 5. Authentication in Swagger UI

drf-spectacular detects Simple JWT and adds the `Bearer` security scheme automatically. To call protected endpoints from Swagger UI:

1. Call `POST /api/v1/auth/token/` with your email and password.
2. Copy the `access` value.
3. Click **Authorize** and paste the token.
4. For tenant endpoints, fill the `X-Organization-ID` field on the operation.

Public endpoints (register, token, password reset, health) declare `auth=[]` in `extend_schema` so they do not show a lock.

## 6. The schema file and the check

The schema is generated into `backend/schema.yml` and committed.

```bash
python manage.py spectacular --validate --fail-on-warn --file schema.yml
```

- `--validate` checks that the result is a valid OpenAPI document.
- `--fail-on-warn` turns every warning into a failure. Typical warnings: a view without a serializer, a `SerializerMethodField` without a type hint, two serializers with the same component name. Fix them at the source: add `@extend_schema_field`, type hints, or `serializer_class`.

This command is part of the standard checks and of CI (phase 12). If `schema.yml` is different after running it, commit the new file.

The frontend generates TypeScript types from the same file:

```bash
# frontend/
npm run gen:api     # openapi-typescript ../backend/schema.yml -o src/api/schema.d.ts
```

So a change in a serializer shows up as a TypeScript error in the frontend, instead of a runtime bug.

## 7. Manual testing with Postman

Postman can import the schema: **Import** -> select `backend/schema.yml`. It creates a collection with every endpoint. Create a Postman environment with `base_url`, `access_token` and `organization_id` variables.

## 8. Review checklist for a new endpoint

- It appears under the correct tag in `/api/docs/`.
- The request example in Swagger UI can be executed without editing the structure.
- Every status code the endpoint can return is listed.
- The description states the allowed roles and, for actions, the allowed statuses.
- `schema.yml` is updated and committed.
- The endpoint is listed in [02-api-design.md](02-api-design.md). If the implementation differs from that file, update the file.
