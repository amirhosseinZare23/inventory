# Database Design

This file defines every model. Phase files refer to it instead of repeating field lists. If a model must change, change this file in the same commit.

## 1. ER diagram

```mermaid
erDiagram
    User ||--o{ Membership : has
    Organization ||--o{ Membership : has
    Organization ||--o{ Warehouse : owns
    Organization ||--o{ Category : owns
    Organization ||--o{ Unit : owns
    Organization ||--o{ Product : owns
    Organization ||--o{ Supplier : owns
    Organization ||--o{ Customer : owns
    Category ||--o{ Category : parent
    Category ||--o{ Product : groups
    Unit ||--o{ Product : measures
    Product ||--o{ InventoryBalance : stocked
    Warehouse ||--o{ InventoryBalance : holds
    Product ||--o{ StockMovement : moved
    Warehouse ||--o{ StockMovement : at
    User ||--o{ StockMovement : created
    Supplier ||--o{ PurchaseOrder : supplies
    Warehouse ||--o{ PurchaseOrder : receives
    PurchaseOrder ||--|{ PurchaseOrderItem : contains
    PurchaseOrder ||--o{ PurchaseReceipt : received_by
    Product ||--o{ PurchaseOrderItem : ordered
    Customer ||--o{ SalesOrder : orders
    Warehouse ||--o{ SalesOrder : ships
    SalesOrder ||--|{ SalesOrderItem : contains
    Product ||--o{ SalesOrderItem : sold
    Warehouse ||--o{ StockTransfer : source
    Warehouse ||--o{ StockTransfer : destination
    StockTransfer ||--|{ StockTransferItem : contains
    Product ||--o{ StockTransferItem : transferred
    Organization ||--o{ AuditLog : records
    User ||--o{ AuditLog : acts
    Organization ||--o{ Notification : has
```

## 2. Base models (`common/models.py`)

`TimeStampedModel` (abstract): `created_at` (auto_now_add), `updated_at` (auto_now).

`OrganizationOwnedModel` (abstract, extends `TimeStampedModel`): `organization` FK to `organizations.Organization`, `on_delete=PROTECT`, `related_name="+"`.

Every model below marked **tenant** inherits `OrganizationOwnedModel`.

## 3. Accounts and organizations

### User (`accounts`)

Custom model based on `AbstractBaseUser` and `PermissionsMixin`. Login is by email.

| Field | Type | Notes |
|---|---|---|
| email | EmailField | Stored lower-case. `USERNAME_FIELD` |
| full_name | CharField(150) | |
| preferred_language | CharField(2) | `fa` or `en`, default `fa`. Used by the UI |
| is_active | BooleanField | default True |
| is_staff | BooleanField | default False. Django Admin access |
| date_joined | DateTimeField | |

Constraints: unique on `Lower("email")`.

### Organization (`organizations`)

| Field | Type | Notes |
|---|---|---|
| name | CharField(150) | |
| slug | SlugField | unique |
| is_active | BooleanField | default True |
| created_by | FK User | `PROTECT` |
| created_at, updated_at | | |

### Membership (`organizations`)

| Field | Type | Notes |
|---|---|---|
| user | FK User | `CASCADE`, `related_name="memberships"` |
| organization | FK Organization | `CASCADE`, `related_name="memberships"` |
| role | TextChoices | `OWNER`, `ADMIN`, `MANAGER`, `OPERATOR`, `VIEWER` |
| is_active | BooleanField | default True |
| created_at, updated_at | | |

Constraints: unique `(user, organization)`.

### OrganizationSequence (`organizations`, added in phase 6)

Generates document numbers such as `PO-000001` without gaps or duplicates under concurrency.

| Field | Type | Notes |
|---|---|---|
| organization | FK Organization | |
| key | CharField(20) | `PO`, `SO`, `TR` |
| last_value | PositiveIntegerField | default 0 |

Constraints: unique `(organization, key)`. The row is locked with `select_for_update()` while the next number is taken.

## 4. Catalog (all tenant models)

### Warehouse (`warehouses`)

| Field | Type | Notes |
|---|---|---|
| name | CharField(150) | |
| code | CharField(30) | |
| address | TextField | blank |
| manager | FK User | null, `SET_NULL` |
| is_active | BooleanField | default True |

Constraints: unique `(organization, code)`.

### Category (`products`)

| Field | Type | Notes |
|---|---|---|
| name | CharField(150) | |
| parent | FK self | null, `PROTECT` |
| is_active | BooleanField | default True |

Constraints: unique `(organization, parent, name)` with `nulls_distinct=False`, so two root categories (where `parent` is NULL) cannot share a name either; a category cannot be its own parent (check constraint plus service validation against cycles).

### Unit (`products`)

| Field | Type | Notes |
|---|---|---|
| name | CharField(50) | `piece`, `kilogram` |
| symbol | CharField(10) | `pc`, `kg` |

Constraints: unique `(organization, name)`.

### Product (`products`)

| Field | Type | Notes |
|---|---|---|
| name | CharField(200) | |
| sku | CharField(50) | |
| barcode | CharField(64) | blank |
| description | TextField | blank |
| category | FK Category | null, `PROTECT` |
| unit | FK Unit | `PROTECT` |
| purchase_price | Decimal(14,2) | default 0 |
| selling_price | Decimal(14,2) | default 0 |
| minimum_stock | Decimal(14,3) | default 0 |
| is_active | BooleanField | default True |

Constraints:

- unique `(organization, sku)`
- unique `(organization, barcode)` where `barcode != ""`
- check `purchase_price >= 0`, `selling_price >= 0`, `minimum_stock >= 0`

Indexes: `(organization, name)`, `(organization, is_active)`.

### Supplier (`suppliers`) and Customer (`customers`)

Same shape for both.

| Field | Type | Notes |
|---|---|---|
| name | CharField(200) | |
| email | EmailField | blank |
| phone | CharField(30) | blank |
| address | TextField | blank |
| is_active | BooleanField | default True |

Constraints: unique `(organization, name)`.

## 5. Inventory (tenant models)

### InventoryBalance

The current quantity of one product in one warehouse. A cache of the movement history that makes reads fast.

| Field | Type | Notes |
|---|---|---|
| product | FK Product | `PROTECT` |
| warehouse | FK Warehouse | `PROTECT` |
| quantity | Decimal(14,3) | default 0 |

Constraints: unique `(product, warehouse)`; check `quantity >= 0`.

### StockMovement

The permanent record of every stock change. Rows are never updated or deleted. A mistake is corrected with a new, opposite movement.

| Field | Type | Notes |
|---|---|---|
| product | FK Product | `PROTECT` |
| warehouse | FK Warehouse | `PROTECT` |
| movement_type | TextChoices | see below |
| quantity | Decimal(14,3) | Signed. Positive increases stock, negative decreases |
| balance_after | Decimal(14,3) | Balance of the product in the warehouse after this movement |
| reason | CharField(30) | blank. Used by adjustments |
| note | TextField | blank |
| reference_type | CharField(30) | blank. `purchase_receipt`, `sales_order`, `stock_transfer` |
| reference_id | BigIntegerField | null |
| idempotency_key | CharField(64) | null |
| created_by | FK User | `PROTECT` |
| created_at | DateTimeField | auto_now_add (no `updated_at`) |

Movement types: `INITIAL`, `ADJUSTMENT`, `PURCHASE_RECEIPT`, `SALE_DISPATCH`, `TRANSFER_OUT`, `TRANSFER_IN`, `TRANSFER_RETURN`.

Constraints:

- check `quantity != 0`
- check `balance_after >= 0`
- unique `(organization, idempotency_key)` where `idempotency_key IS NOT NULL`

Indexes: `(organization, product, warehouse, -created_at)`, `(reference_type, reference_id)`.

Invariant, tested in phase 5: for every `(product, warehouse)`, `SUM(StockMovement.quantity) == InventoryBalance.quantity`.

## 6. Purchases (tenant models)

### PurchaseOrder

| Field | Type | Notes |
|---|---|---|
| number | CharField(20) | `PO-000001`, generated on create |
| supplier | FK Supplier | `PROTECT` |
| warehouse | FK Warehouse | `PROTECT`. Where goods will be received |
| status | TextChoices | `DRAFT`, `SUBMITTED`, `APPROVED`, `PARTIALLY_RECEIVED`, `RECEIVED`, `REJECTED`, `CANCELLED` |
| note | TextField | blank |
| created_by | FK User | `PROTECT` |
| approved_by | FK User | null, `PROTECT` |
| approved_at | DateTimeField | null |

Constraints: unique `(organization, number)`.

### PurchaseOrderItem

| Field | Type | Notes |
|---|---|---|
| order | FK PurchaseOrder | `CASCADE`, `related_name="items"` |
| product | FK Product | `PROTECT` |
| quantity | Decimal(14,3) | ordered |
| received_quantity | Decimal(14,3) | default 0 |
| unit_price | Decimal(14,2) | price at order time |

Constraints: unique `(order, product)`; check `quantity > 0`; check `unit_price >= 0`; check `received_quantity >= 0 AND received_quantity <= quantity`.

### PurchaseReceipt

One row per receiving event. Its movements point to it through `reference_type="purchase_receipt"`.

| Field | Type | Notes |
|---|---|---|
| order | FK PurchaseOrder | `PROTECT`, `related_name="receipts"` |
| received_by | FK User | `PROTECT` |
| idempotency_key | CharField(64) | null |
| note | TextField | blank |

Constraints: unique `(organization, idempotency_key)` where not null.

## 7. Sales (tenant models)

### SalesOrder

| Field | Type | Notes |
|---|---|---|
| number | CharField(20) | `SO-000001` |
| customer | FK Customer | `PROTECT` |
| warehouse | FK Warehouse | `PROTECT`. Where goods are dispatched from |
| status | TextChoices | `DRAFT`, `CONFIRMED`, `DISPATCHED`, `CANCELLED` |
| note | TextField | blank |
| created_by | FK User | `PROTECT` |
| confirmed_by, dispatched_by | FK User | null, `PROTECT` |
| confirmed_at, dispatched_at | DateTimeField | null |

Constraints: unique `(organization, number)`.

### SalesOrderItem

| Field | Type | Notes |
|---|---|---|
| order | FK SalesOrder | `CASCADE`, `related_name="items"` |
| product | FK Product | `PROTECT` |
| quantity | Decimal(14,3) | |
| unit_price | Decimal(14,2) | price at order time |

Constraints: unique `(order, product)`; check `quantity > 0`; check `unit_price >= 0`.

## 8. Transfers (tenant models)

### StockTransfer

| Field | Type | Notes |
|---|---|---|
| number | CharField(20) | `TR-000001` |
| source | FK Warehouse | `PROTECT`, `related_name="outgoing_transfers"` |
| destination | FK Warehouse | `PROTECT`, `related_name="incoming_transfers"` |
| status | TextChoices | `DRAFT`, `IN_TRANSIT`, `RECEIVED`, `CANCELLED` |
| note | TextField | blank |
| created_by | FK User | `PROTECT` |
| shipped_by, received_by | FK User | null, `PROTECT` |
| shipped_at, received_at | DateTimeField | null |

Constraints: unique `(organization, number)`; check `source != destination`.

### StockTransferItem

| Field | Type | Notes |
|---|---|---|
| transfer | FK StockTransfer | `CASCADE`, `related_name="items"` |
| product | FK Product | `PROTECT` |
| quantity | Decimal(14,3) | |

Constraints: unique `(transfer, product)`; check `quantity > 0`.

## 9. Audit, notifications, exports

### AuditLog (`audit`, tenant)

| Field | Type | Notes |
|---|---|---|
| actor | FK User | null, `SET_NULL` |
| action | CharField(50) | `STOCK_ADJUSTMENT`, `PURCHASE_APPROVED`, `MEMBER_ROLE_CHANGED`, ... |
| resource_type | CharField(50) | `product`, `purchase_order`, ... |
| resource_id | BigIntegerField | |
| changes | JSONField | `{"before": {...}, "after": {...}}` |
| metadata | JSONField | IP address, user agent |
| created_at | DateTimeField | |

Indexes: `(organization, -created_at)`, `(resource_type, resource_id)`. Rows are append-only.

### Notification (`notifications`, tenant)

| Field | Type | Notes |
|---|---|---|
| recipient | FK User | `CASCADE` |
| type | CharField(30) | `LOW_STOCK`, `EXPORT_READY` |
| params | JSONField | Data the UI needs to render the text in the active language |
| read_at | DateTimeField | null |

The backend stores no display text. The frontend builds the sentence from `type` and `params`.

### ReportExport (`reports`, tenant)

| Field | Type | Notes |
|---|---|---|
| report | CharField(30) | `inventory`, `movements`, `purchases`, `sales` |
| filters | JSONField | |
| status | TextChoices | `PENDING`, `RUNNING`, `DONE`, `FAILED` |
| file | FileField | blank |
| requested_by | FK User | `PROTECT` |
| finished_at | DateTimeField | null |

## 10. `on_delete` cheat sheet

| Option | Meaning | Used for |
|---|---|---|
| `PROTECT` | Refuse to delete the parent while children exist | Almost everything: products, warehouses, suppliers, users on documents |
| `CASCADE` | Delete children with the parent | Order lines when a draft order is deleted, memberships |
| `SET_NULL` | Keep the child, clear the link | Warehouse manager, audit actor |

## 11. Status transitions

```text
PurchaseOrder   DRAFT -> SUBMITTED -> APPROVED -> PARTIALLY_RECEIVED -> RECEIVED
                SUBMITTED -> REJECTED
                DRAFT | SUBMITTED | APPROVED -> CANCELLED

SalesOrder      DRAFT -> CONFIRMED -> DISPATCHED
                DRAFT | CONFIRMED -> CANCELLED

StockTransfer   DRAFT -> IN_TRANSIT -> RECEIVED
                DRAFT -> CANCELLED
                IN_TRANSIT -> CANCELLED   (stock returns to the source warehouse)
```

Any other transition raises `InvalidStateError` (HTTP 409, code `invalid_state`).
