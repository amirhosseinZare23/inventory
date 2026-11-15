# Using the API with Postman

Postman can build a complete collection from the OpenAPI schema.

## Import

1. Start the stack (`docker compose up`) or the development server.
2. In Postman: **Import** → **File** → choose `backend/schema.yml`
   (or **Link** → `http://localhost:8080/api/schema/`).
3. Postman creates a collection with one request per endpoint, grouped by tag.

## Environment

Create an environment with these variables:

| Variable | Example |
|---|---|
| `baseUrl` | `http://localhost:8080` |
| `access_token` | (filled by the script below) |
| `organization_id` | `1` |

On the collection, set:

- **Authorization**: type *Bearer Token*, token `{{access_token}}`.
- **Headers**: `X-Organization-ID: {{organization_id}}`.

## Log in automatically

Add this as the *Tests* script of `POST /api/v1/auth/token/`:

```javascript
const body = pm.response.json();
pm.environment.set("access_token", body.access);
pm.environment.set("refresh_token", body.refresh);
```

Send the token request once; every other request then uses the new access token. When it
expires (after 15 minutes), send the token request again or call the refresh endpoint.

## Keeping the collection current

The schema changes when the API changes. Re-import `backend/schema.yml` and choose
*Replace* to update the collection.
