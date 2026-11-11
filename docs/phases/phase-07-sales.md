# Phase 7 — Sales

Goal: sales orders that are confirmed, then dispatched. Dispatch decreases stock and can never make it negative.

Branch: `feature/sales`.

Endpoints: `docs/02-api-design.md` section 8. Models: `docs/01-database-design.md` section 7.

The structure mirrors purchases, so this phase goes faster. The new part is checking availability.

```text
DRAFT -> CONFIRMED -> DISPATCHED
DRAFT | CONFIRMED -> CANCELLED
```

Scope of this version

- An order is dispatched completely or not at all. Partial dispatch is not supported.
- Confirming checks that stock is available at that moment but does not reserve it. Another order may take the stock before dispatch; dispatch checks again under a lock and fails cleanly if stock is gone. Reservation is described at the end of this file as an optional extension.

---

### Commit 7.1 — `feat(sales): add sales order models`

Changes: `apps/sales/` with `SalesOrder`, `SalesOrderItem`, constraints, admin, factories, migration. Numbers use `next_number(key="SO")`.

Tests

- `test_item_quantity_must_be_positive`
- `test_product_unique_per_order`
- `test_number_unique_per_organization`

---

### Commit 7.2 — `feat(sales): add draft sales order API`

Changes

- `services.py`: `create_sales_order`, `update_sales_order` (same pattern as purchases).
- Serializers (read with nested items and `total_amount`; write for validation), selectors with `select_related` and `prefetch_related`, `SalesOrderViewSet` (list, create, retrieve, partial_update), filters and search.
- Swagger tag `Sales`.

Rules

- At least one item; no duplicate products; customer, warehouse and products belong to the organization and are active.
- `unit_price` defaults to the product's `selling_price` when omitted, and is stored on the item. Later price changes do not affect existing orders.
- Creating or editing an order never changes stock.
- Only `DRAFT` orders can be edited.

Tests

- `test_create_order_returns_draft_with_number`
- `test_unit_price_defaults_to_selling_price`
- `test_price_change_does_not_affect_existing_order`
- `test_inactive_product_rejected`
- `test_customer_from_other_organization_rejected`
- `test_create_does_not_change_stock`
- `test_patch_non_draft_returns_409`
- `test_viewer_cannot_create`

---

### Commit 7.3 — `feat(sales): add confirm and cancel actions with availability check`

Changes

- `apps/inventory/selectors.py`: `available_quantities(*, organization, warehouse, product_ids) -> dict[int, Decimal]`.
- `apps/sales/services.py`:
  - `confirm_order(*, order, user)`: lock the order; status must be `DRAFT`; compare each item with the available quantity in the order's warehouse; if any is short, raise `InsufficientStockError` whose `details.items` lists every short product with `available` and `requested`; otherwise set `CONFIRMED`, `confirmed_by`, `confirmed_at`.
  - `cancel_order(*, order, user)`: allowed from `DRAFT` and `CONFIRMED`.
- Actions `confirm` and `cancel` on the viewset. Swagger with `409` responses documented.

Rules

- Confirm by MANAGER and above; cancel by MANAGER and above.
- The error lists all short products, not only the first.
- Neither action changes stock.

Tests

- `test_confirm_with_enough_stock_sets_confirmed`
- `test_confirm_with_insufficient_stock_returns_409_listing_all_short_items`
- `test_confirm_checks_only_the_order_warehouse`
- `test_confirm_does_not_change_stock`
- `test_cancel_from_draft_and_confirmed`
- `test_cancel_dispatched_returns_409`
- `test_operator_cannot_confirm`

---

### Commit 7.4 — `feat(sales): add dispatch action that decreases stock`

Changes

- `dispatch_order(*, order, user)`:
  1. Transaction; lock the order row.
  2. Status must be `CONFIRMED`; otherwise `InvalidStateError`.
  3. Call `inventory.services.apply_stock_changes` with one `SALE_DISPATCH` change per item (negative quantity, `reference_type="sales_order"`, `reference_id=order.id`).
  4. Set `DISPATCHED`, `dispatched_by`, `dispatched_at`.
- `dispatch` action; Swagger example and responses.

Rules

- Dispatch by OPERATOR and above.
- If any item is short, nothing is dispatched: no stock change, status stays `CONFIRMED`, response `409 insufficient_stock`.
- A dispatched order cannot be dispatched again: the second request gets `409 invalid_state` (the status check on the locked row is what makes a retry safe here).
- The user who dispatched is recorded.

Tests

- `test_dispatch_decreases_stock_and_sets_dispatched`
- `test_dispatch_records_user_and_time`
- `test_dispatch_creates_movements_referencing_order`
- `test_dispatch_more_than_available_returns_409_and_changes_nothing` (required scenario 5)
- `test_dispatch_is_atomic_when_second_item_is_short`
- `test_dispatch_twice_returns_409`
- `test_dispatch_draft_returns_409`
- `test_concurrent_dispatch_of_two_orders_for_last_stock` (concurrency marker: two confirmed orders for the same last units; one dispatches, the other gets `InsufficientStockError`; stock is 0)
- `test_concurrent_double_dispatch_of_same_order` (one success, one `InvalidStateError`; stock decreased once)

---

### Commit 7.5 — [FE] `feat(frontend): add sales order pages`

Changes

- `src/features/sales/`: list, create and edit form (customer, warehouse, items; shows the available quantity next to each selected product), detail page with confirm, dispatch and cancel buttons by status and role.
- An insufficient-stock response is rendered as a table of short products with available and requested quantities.
- Locale files `sales.json`.

Verify

- Full flow: create, confirm, dispatch; the inventory page shows the decrease and the movement links back to the order number.
- Ordering more than available shows the shortage table on confirm.

---

## Finish the phase

Merge `feature/sales` into `develop`.

## Optional extension: stock reservation

Implement only after phase 9 if you want more practice. It is not required by later phases.

- Add `reserved_quantity` to `InventoryBalance` with a check `reserved_quantity <= quantity`. Available = `quantity - reserved_quantity`.
- `confirm_order` reserves under the balance lock; `cancel_order` releases; `dispatch_order` releases and decreases in one step.
- Adjustments and transfers must respect the reserved amount.
- Suggested commit: `feat(inventory): add stock reservation for confirmed sales orders`.
