# Phase 6 — Purchasing

Goal: purchase orders with a status workflow. Stock increases only when goods are received, and receiving can happen in several partial deliveries.

Branch: `feature/purchases`.

Endpoints: `docs/02-api-design.md` section 7. Models: `docs/01-database-design.md` sections 3 (`OrganizationSequence`) and 6. Transitions: section 11.

New concept: the state machine. An order has a status, and each action is allowed only from certain statuses. The pattern you build here is reused for sales and transfers.

```text
DRAFT -> SUBMITTED -> APPROVED -> PARTIALLY_RECEIVED -> RECEIVED
            |
            v
         REJECTED          DRAFT | SUBMITTED | APPROVED -> CANCELLED
```

---

### Commit 6.1 — `feat(purchases): add purchase order models and number sequence`

Changes

- `apps/organizations/models.py`: `OrganizationSequence`; `apps/organizations/services.py`: `next_number(*, organization, key, width=6) -> str` which locks the sequence row with `select_for_update()`, increments it and returns for example `PO-000001`. It must be called inside a transaction.
- `apps/purchases/`: `PurchaseOrder`, `PurchaseOrderItem`, `PurchaseReceipt` with constraints; admin with items inline (read-only once the order is not a draft); factories; migrations for both apps.
- `common/exceptions.py`: `InvalidStateError` (409, `invalid_state`, details: `current`, `allowed`).

Rules

- Numbers are unique per organization and have no duplicates under concurrency.
- `received_quantity` can never exceed `quantity` (check constraint).
- A product appears at most once in an order.

Tests

- `test_next_number_increments_per_organization_and_key`
- `test_next_number_is_unique_under_concurrency` (threads, `transaction=True`)
- `test_item_quantity_must_be_positive`
- `test_received_quantity_cannot_exceed_ordered`
- `test_product_unique_per_order`

---

### Commit 6.2 — `feat(purchases): add draft purchase order API`

Why: the first nested write. The client sends an order with its items in one request, and the server saves them together.

Changes

- `services.py`:
  - `create_purchase_order(*, organization, user, supplier, warehouse, items, note)`: atomic; takes the next number; creates the order as `DRAFT` and its items.
  - `update_purchase_order(*, order, user, **data)`: only for `DRAFT`; when `items` is given, replaces all items.
- `serializers.py`: `PurchaseOrderItemSerializer`, `PurchaseOrderSerializer` (read: nested items, `total_amount`, `supplier_detail`, `warehouse_detail`), `PurchaseOrderWriteSerializer` (validation only; calls the services).
- `selectors.py`: `purchase_order_list(organization)` with `select_related("supplier", "warehouse", "created_by")`, `prefetch_related("items__product")` and `total_amount` annotated as `Sum(F("items__quantity") * F("items__unit_price"))`.
- `PurchaseOrderViewSet`: list, create, retrieve, partial_update. No delete: an unwanted draft is cancelled.
- Filters: `status`, `supplier`, `warehouse`, `created_after`, `created_before`. Search: `number`.
- Swagger tag `Purchases` with a create example.

Rules

- At least one item. No duplicate products in `items`.
- Supplier, warehouse and all products belong to the organization and are active.
- Creating or editing a purchase order never changes stock (required scenario 4).
- `PATCH` on an order that is not `DRAFT` returns `409 invalid_state`.
- `status`, `number`, `received_quantity` are read-only.

Tests

- `test_create_order_with_items_returns_draft_with_number`
- `test_create_does_not_change_stock`
- `test_create_requires_at_least_one_item`
- `test_duplicate_product_in_items_rejected`
- `test_inactive_product_rejected`
- `test_supplier_from_other_organization_rejected`
- `test_patch_replaces_items_on_draft`
- `test_patch_non_draft_returns_409`
- `test_viewer_cannot_create`
- `test_list_query_count_is_constant`
- `test_total_amount_is_sum_of_lines`

---

### Commit 6.3 — `feat(purchases): add submit, approve, reject and cancel actions`

Changes

- `services.py`: `submit_order`, `approve_order`, `reject_order`, `cancel_order`. Each one:
  1. opens a transaction,
  2. reloads the order with `select_for_update()`,
  3. checks the current status against the allowed statuses and raises `InvalidStateError` otherwise,
  4. sets the new status and related fields (`approved_by`, `approved_at`),
  5. saves.
- A small table at the top of the module, `ALLOWED_TRANSITIONS`, used by all four functions.
- `@action(detail=True, methods=["post"])` for each on the viewset, with entries in `role_map`.
- Swagger: each action states its allowed statuses and roles; responses `200`, `403`, `409`.

Rules

- Roles as in the API design: submit by OPERATOR and above; approve, reject and cancel by MANAGER and above.
- None of these actions changes stock.
- An order with any received quantity cannot be cancelled.
- The status is checked on the locked row, so two simultaneous approvals result in one success and one `409`.

Tests

- `test_submit_moves_draft_to_submitted`
- `test_approve_sets_approver_and_time`
- `test_reject_only_from_submitted`
- `test_cancel_allowed_from_draft_submitted_approved`
- `test_cancel_after_partial_receive_returns_409` (add after 6.4, or build the state with the factory)
- `test_invalid_transitions_return_409` (parametrized over every status and action pair that is not allowed)
- `test_operator_cannot_approve`
- `test_actions_do_not_change_stock`

---

### Commit 6.4 — `feat(purchases): add goods receiving with partial deliveries`

Why: this is where the purchasing workflow meets the inventory engine.

Changes

- `services.py`: `receive_order(*, order, user, items=None, note="", idempotency_key=None)`:
  1. Transaction; lock the order row.
  2. If a `PurchaseReceipt` with this idempotency key exists, return the order unchanged.
  3. Status must be `APPROVED` or `PARTIALLY_RECEIVED`.
  4. If `items` is `None`, receive everything outstanding. Otherwise validate each line: the product is on the order, quantity is positive and not more than `quantity - received_quantity`.
  5. Create the `PurchaseReceipt`.
  6. Call `inventory.services.apply_stock_changes` with one `PURCHASE_RECEIPT` change per line (positive quantity, `reference_type="purchase_receipt"`, `reference_id=receipt.id`, warehouse of the order).
  7. Increase each item's `received_quantity`.
  8. New status: `RECEIVED` when every item is fully received, otherwise `PARTIALLY_RECEIVED`.
- `PurchaseReceiveSerializer`; `receive` action; receipts listed in the order detail response.
- Swagger: examples for a partial and a full receive; the `Idempotency-Key` header.

Rules

- Stock increases by exactly the received quantities, in the order's warehouse.
- Receiving more than the outstanding quantity returns `400` with the offending product in `details`.
- A repeated request with the same key does nothing and returns `200` with the current order.
- Everything happens in one transaction: if any line fails, no stock changes and no receipt exists.

Tests

- `test_full_receive_increases_stock_and_sets_received`
- `test_partial_receive_sets_partially_received`
- `test_second_partial_receive_completes_order`
- `test_receive_without_items_receives_all_outstanding`
- `test_receive_more_than_outstanding_returns_400`
- `test_receive_product_not_on_order_returns_400`
- `test_receive_in_draft_returns_409`
- `test_receive_creates_movements_referencing_receipt`
- `test_receive_is_idempotent_with_key`
- `test_receive_is_atomic` (make the second line fail; the first line's stock is unchanged)
- `test_viewer_cannot_receive`

Verify in Swagger UI: create, submit, approve, receive part, receive the rest. After each step check `GET /inventory/?product=` and `GET /inventory/movements/?reference_type=purchase_receipt`.

---

### Commit 6.5 — [FE] `feat(frontend): add purchase order pages`

Changes

- `src/features/purchases/`: list page (status filter, search by number), create and edit form with a dynamic items table (product select, quantity, unit price defaulting to the product's purchase price, line total, order total), detail page.
- Detail page: status badge, items with ordered, received and outstanding quantities, receipts history, and action buttons that depend on status and role.
- Receive dialog: outstanding quantities pre-filled and editable; sends an `Idempotency-Key`.
- `StatusBadge` shared component. `errors.json`: `invalid_state`.
- Locale files `purchases.json` with all statuses and actions.

Verify

- The complete flow in the UI with two partial deliveries.
- After an action, the buttons that are no longer allowed disappear.
- If another user changed the status meanwhile, the `invalid_state` message is shown and the page reloads the order.

---

## Finish the phase

Merge `feature/purchases` into `develop`.

Questions to answer before moving on

- Why is the order row locked before its status is checked?
- Which function is the only one in this app that changes stock, and which inventory function does it call?
- What makes a retried receive request safe?
