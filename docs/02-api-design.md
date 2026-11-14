# API Design

Target specification of the REST API. Endpoints are built gradually; the phase that adds each group is noted in its heading.

## 1. General rules

- Base path: `/api/v1/`.
- Authentication: `Authorization: Bearer <access token>` on every endpoint except register, token, token refresh, password reset and health.
- Tenant: endpoints marked **org** require the header `X-Organization-ID: <organization id>`. The server checks that the user has an active membership in that organization.
- Format, pagination, errors and status codes: see [00-conventions.md](00-conventions.md).

Paginated response:

```json
{
  "count": 135,
  "next": "http://localhost:8080/api/v1/products/?page=2",
  "previous": null,
  "results": []
}
```

Role shorthand used in the tables:

| Shorthand | Roles allowed |
|---|---|
| Any | OWNER, ADMIN, MANAGER, OPERATOR, VIEWER |
| Op+ | OWNER, ADMIN, MANAGER, OPERATOR |
| Mgr+ | OWNER, ADMIN, MANAGER |
| Adm+ | OWNER, ADMIN |
| Reports | OWNER, ADMIN, MANAGER, VIEWER |

## 2. System (phase 1)

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/api/health/` | none | `{"status": "ok", "database": "ok", "redis": "ok"}` |
| GET | `/api/schema/` | none | OpenAPI schema |
| GET | `/api/docs/` | none | Swagger UI |
| GET | `/api/redoc/` | none | ReDoc |

## 3. Accounts (phase 2)

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/auth/register/` | none | Create a user |
| POST | `/auth/token/` | none | Email + password, returns `access` and `refresh` |
| POST | `/auth/token/refresh/` | none | Returns a new `access` and a rotated `refresh` |
| POST | `/auth/logout/` | user | Blacklists the given refresh token. 204 |
| GET | `/users/me/` | user | Current user with memberships |
| PATCH | `/users/me/` | user | Update `full_name`, `preferred_language` |
| POST | `/auth/password/change/` | user | `old_password`, `new_password` |
| POST | `/auth/password/reset/` | none | `email`. Always 200, sends an email if the user exists |
| POST | `/auth/password/reset/confirm/` | none | `uid`, `token`, `new_password` |

Register request and response:

```json
{"email": "sara@example.com", "full_name": "Sara Ahmadi", "password": "a-strong-password"}
```

```json
{"id": 1, "email": "sara@example.com", "full_name": "Sara Ahmadi", "preferred_language": "fa"}
```

`GET /users/me/` response:

```json
{
  "id": 1,
  "email": "sara@example.com",
  "full_name": "Sara Ahmadi",
  "preferred_language": "fa",
  "memberships": [
    {"organization": {"id": 3, "name": "Acme", "slug": "acme"}, "role": "OWNER"}
  ]
}
```

## 4. Organizations (phase 3)

These endpoints identify the organization in the path and do not use the header.

| Method | Path | Role | Description |
|---|---|---|---|
| POST | `/organizations/` | user | Create. The creator becomes OWNER |
| GET | `/organizations/` | user | Organizations the user belongs to |
| GET | `/organizations/{id}/` | Any | Detail |
| PATCH | `/organizations/{id}/` | Adm+ | Update `name` |
| GET | `/organizations/{id}/members/` | Adm+ | List members |
| POST | `/organizations/{id}/members/` | Adm+ | Add an existing user by email with a role |
| PATCH | `/organizations/{id}/members/{member_id}/` | Adm+ | Change role or `is_active` |
| DELETE | `/organizations/{id}/members/{member_id}/` | Adm+ | Remove member |

Member rules:

- Only an OWNER can grant or remove the OWNER role, or change another OWNER.
- The last active OWNER cannot be removed, deactivated or demoted (`409 last_owner`).
- Adding an email with no account returns `400 validation_error` on `email` with code `user_not_found`.

## 5. Catalog (phase 4) — org

Each resource supports `GET list`, `POST`, `GET detail`, `PATCH`, `PUT`, `DELETE`. `DELETE` deactivates the record (`is_active=false`) and returns 204; nothing is removed from the database.

| Resource | Path | Read | Write | Filters | Search | Ordering |
|---|---|---|---|---|---|---|
| Warehouses | `/warehouses/` | Any | Adm+ | `is_active` | `name`, `code` | `name`, `code`, `created_at` |
| Categories | `/categories/` | Any | Mgr+ | `parent`, `is_active` | `name` | `name` |
| Units | `/units/` | Any | Mgr+ | | `name`, `symbol` | `name` |
| Products | `/products/` | Any | Mgr+ | `category`, `unit`, `is_active`, `min_price`, `max_price` | `name`, `sku`, `barcode` | `name`, `sku`, `selling_price`, `created_at` |
| Suppliers | `/suppliers/` | Any | Mgr+ | `is_active` | `name`, `email`, `phone` | `name`, `created_at` |
| Customers | `/customers/` | Any | Mgr+ | `is_active` | `name`, `email`, `phone` | `name`, `created_at` |

Product import (phase 10):

| Method | Path | Role | Description |
|---|---|---|---|
| POST | `/products/import/` | Mgr+ | Upload a CSV (multipart, field `file`, at most 2 MB). Returns 202 |
| GET | `/products/import/{id}/` | Mgr+ | Status, counts and per-row error codes |

The roadmap listed a separate `/products/search/` endpoint. It is replaced by `GET /products/?search=`, which is the standard DRF approach.

Product request:

```json
{
  "name": "Industrial Bearing",
  "sku": "BRG-001",
  "barcode": "123456789",
  "category": 1,
  "unit": 2,
  "purchase_price": "12.50",
  "selling_price": "18.00",
  "minimum_stock": "20.000"
}
```

Product response adds `id`, `is_active`, `created_at`, `updated_at` and nested read-only summaries: `category_detail: {id, name}`, `unit_detail: {id, name, symbol}`.

## 6. Inventory (phase 5) — org

| Method | Path | Role | Description |
|---|---|---|---|
| GET | `/inventory/` | Any | Balances. Filters: `warehouse`, `product`, `category`, `in_stock` |
| GET | `/inventory/{id}/` | Any | One balance |
| GET | `/inventory/summary/` | Any | Total quantity per product across warehouses |
| GET | `/inventory/low-stock/` | Any | Products whose total quantity is below `minimum_stock` |
| GET | `/inventory/movements/` | Any | History. Filters: `product`, `warehouse`, `movement_type`, `created_after`, `created_before`, `reference_type`, `reference_id` |
| POST | `/inventory/adjustments/` | Mgr+ | Create a manual stock change |

Adjustment request. Optional header `Idempotency-Key: <unique string>`.

```json
{
  "product": 10,
  "warehouse": 1,
  "quantity": "-5.000",
  "reason": "DAMAGE",
  "note": "Broken during handling"
}
```

`reason` is one of `INITIAL_STOCK`, `COUNT_CORRECTION`, `DAMAGE`, `LOSS`, `OTHER`. `INITIAL_STOCK` creates an `INITIAL` movement; the others create `ADJUSTMENT`.

Response `201` is the created movement:

```json
{
  "id": 88,
  "product": 10,
  "warehouse": 1,
  "movement_type": "ADJUSTMENT",
  "quantity": "-5.000",
  "balance_after": "95.000",
  "reason": "DAMAGE",
  "note": "Broken during handling",
  "reference_type": "",
  "reference_id": null,
  "created_by": 1,
  "created_at": "2026-11-11T10:15:00Z"
}
```

Repeating the request with the same `Idempotency-Key` returns the original movement with `200` and changes nothing.

Errors: `409 insufficient_stock`, `400 validation_error` (zero quantity, inactive product or warehouse).

## 7. Purchases (phase 6) — org

| Method | Path | Role | Allowed in status | Description |
|---|---|---|---|---|
| GET | `/purchases/` | Any | | Filters: `status`, `supplier`, `warehouse`, `created_after`, `created_before`. Search: `number` |
| POST | `/purchases/` | Op+ | | Create a DRAFT with items |
| GET | `/purchases/{id}/` | Any | | Detail with items and receipts |
| PATCH | `/purchases/{id}/` | Op+ | DRAFT | Update header, replace items |
| POST | `/purchases/{id}/submit/` | Op+ | DRAFT | -> SUBMITTED |
| POST | `/purchases/{id}/approve/` | Mgr+ | SUBMITTED | -> APPROVED |
| POST | `/purchases/{id}/reject/` | Mgr+ | SUBMITTED | -> REJECTED |
| POST | `/purchases/{id}/cancel/` | Mgr+ | DRAFT, SUBMITTED, APPROVED | -> CANCELLED |
| POST | `/purchases/{id}/receive/` | Op+ | APPROVED, PARTIALLY_RECEIVED | Receive goods, increase stock |

Create request:

```json
{
  "supplier": 5,
  "warehouse": 1,
  "note": "",
  "items": [
    {"product": 10, "quantity": "100.000", "unit_price": "12.50"}
  ]
}
```

Receive request. Optional header `Idempotency-Key`. Omitting `items` receives everything that is still outstanding.

```json
{
  "items": [
    {"product": 10, "quantity": "40.000"}
  ],
  "note": "First delivery"
}
```

The response is the updated purchase order. Errors: `409 invalid_state`, `400 validation_error` when a quantity exceeds the outstanding amount or the product is not on the order.

## 8. Sales (phase 7) — org

| Method | Path | Role | Allowed in status | Description |
|---|---|---|---|---|
| GET | `/sales/` | Any | | Filters: `status`, `customer`, `warehouse`, dates. Search: `number` |
| POST | `/sales/` | Op+ | | Create a DRAFT with items |
| GET | `/sales/{id}/` | Any | | Detail |
| PATCH | `/sales/{id}/` | Op+ | DRAFT | Update header, replace items |
| POST | `/sales/{id}/confirm/` | Mgr+ | DRAFT | Checks availability, -> CONFIRMED |
| POST | `/sales/{id}/dispatch/` | Op+ | CONFIRMED | Decreases stock, -> DISPATCHED |
| POST | `/sales/{id}/cancel/` | Mgr+ | DRAFT, CONFIRMED | -> CANCELLED |

When stock is insufficient, `confirm` and `dispatch` return `409 insufficient_stock` with one entry per short product in `details.items`.

## 9. Transfers (phase 8) — org

| Method | Path | Role | Allowed in status | Description |
|---|---|---|---|---|
| GET | `/transfers/` | Any | | Filters: `status`, `source`, `destination` |
| POST | `/transfers/` | Op+ | | Create a DRAFT with items |
| GET | `/transfers/{id}/` | Any | | Detail |
| PATCH | `/transfers/{id}/` | Op+ | DRAFT | Update |
| POST | `/transfers/{id}/ship/` | Op+ | DRAFT | Decreases source stock, -> IN_TRANSIT |
| POST | `/transfers/{id}/receive/` | Op+ | IN_TRANSIT | Increases destination stock, -> RECEIVED |
| POST | `/transfers/{id}/cancel/` | Mgr+ | DRAFT, IN_TRANSIT | -> CANCELLED. From IN_TRANSIT the stock returns to the source |

## 10. Audit and reports (phase 9) — org

| Method | Path | Role | Description |
|---|---|---|---|
| GET | `/audit-logs/` | Adm+ | Filters: `actor`, `action`, `resource_type`, `resource_id`, dates |
| GET | `/reports/inventory-valuation/` | Reports | Quantity x purchase price, per warehouse and total |
| GET | `/reports/stock-movements/` | Reports | Totals in and out per product for a date range |
| GET | `/reports/purchases/` | Reports | Totals per supplier, most purchased products |
| GET | `/reports/sales/` | Reports | Totals per customer, most sold products |
| GET | `/reports/dashboard/` | Any | Key numbers for the home page, cached for 60 seconds (phase 10) |

Report endpoints accept `date_from`, `date_to` and `warehouse` where meaningful.

## 11. Notifications and exports (phase 10) — org

| Method | Path | Role | Description |
|---|---|---|---|
| GET | `/notifications/` | Any | Own notifications. Filter: `unread` |
| GET | `/notifications/unread-count/` | Any | `{"count": 3}` |
| POST | `/notifications/{id}/read/` | Any | Mark as read |
| POST | `/notifications/read-all/` | Any | Mark all as read |
| POST | `/reports/exports/` | Reports | Start an Excel export. Returns 202 with the export record |
| GET | `/reports/exports/{id}/` | Reports | Status and, when `DONE`, `file_url` |

## 12. Error codes

The frontend translates these codes. Add new codes to this table and to both locale files in the same commit.

| Code | Status | Meaning |
|---|---|---|
| `validation_error` | 400 | Field errors in `details` |
| `organization_required` | 400 | `X-Organization-ID` header is missing or not a number |
| `not_authenticated` | 401 | No valid token |
| `permission_denied` | 403 | Role not allowed, or not a member of the organization |
| `not_found` | 404 | |
| `invalid_state` | 409 | Action not allowed in the current status |
| `insufficient_stock` | 409 | |
| `last_owner` | 409 | The organization would be left without an owner |
| `in_use` | 409 | A unit is used by products and cannot be deleted |
| `invalid_token` | 400 | Password reset link invalid or expired |
| `initial_stock_exists` | 400 | Initial stock was already registered for this product and warehouse |
| `exceeds_outstanding` | 400 | Receiving more than is still outstanding on a purchase order |
| `product_not_on_order` | 400 | Receiving a product that is not on the purchase order |
| `invalid_operation` | 400 | Other business rule broken by the input (see `message`) |
| `throttled` | 429 | Too many requests; `details.wait_seconds` says when to retry |
| `server_error` | 500 | |

Field-level codes inside `validation_error` include the DRF defaults (`required`, `invalid`, `min_value`, `does_not_exist`, `unique`, ...) and these project codes: `inactive`, `cycle`, `not_a_member`, `same_warehouse`, `duplicate_product`, `empty`, `zero`, `user_not_found`, `already_member`, `invalid_password`, `password_invalid`, `invalid_range`, `too_large`, `invalid_type`.
