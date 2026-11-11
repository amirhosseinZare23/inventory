# Phase 5 — Inventory Engine

Goal: a reliable engine that changes stock. Every change goes through one service, is recorded as an immutable movement, keeps the balance correct under concurrent requests and can be retried safely.

Branch: `feature/inventory`.

Endpoints: `docs/02-api-design.md` section 6. Models: `docs/01-database-design.md` section 5.

This is the most important phase of the project. Purchases, sales and transfers are thin workflows on top of what you build here. Go slowly, and make sure you can explain commits 5.2 and 5.6 to someone else.

The problem in one picture

```text
Stock = 10

Request A: read 10 -> 10 >= 10, ok -> write 0
Request B: read 10 -> 10 >= 10, ok -> write 0      both sold 10, stock should be -10

With a row lock:
Request A: lock row, read 10 -> write 0 -> commit, unlock
Request B: waits ............ read 0 -> 0 < 10 -> InsufficientStockError
```

---

### Commit 5.1 — `feat(inventory): add InventoryBalance and StockMovement models`

Changes

- `apps/inventory/` app; both models with all constraints and indexes; `MovementType` choices.
- `StockMovement` is immutable:
  - `save()` raises `ImmutableRecordError` when the row already exists.
  - `delete()` raises.
  - A custom `QuerySet` whose `update()` and `delete()` raise.
- `admin.py`: both models fully read-only (no add, change or delete permission).
- Factories. Migration.

Rules

- One balance row per `(product, warehouse)`.
- A balance can never be negative (`CheckConstraint`). This is the last line of defence if the service has a bug.
- A movement quantity is never zero.

Tests (`test_models.py`)

- `test_balance_unique_per_product_and_warehouse`
- `test_balance_cannot_be_negative` (expect `IntegrityError`)
- `test_movement_quantity_cannot_be_zero`
- `test_movement_cannot_be_updated` (required scenario 8)
- `test_movement_cannot_be_deleted`
- `test_movement_queryset_update_and_delete_are_blocked`

---

### Commit 5.2 — `feat(inventory): add stock change service with row locking`

Why: this function is the only door through which stock changes. Everything about correctness lives here.

Changes

- `common/exceptions.py`: `InsufficientStockError` (409, `insufficient_stock`).
- `apps/inventory/services.py`:

  ```python
  @transaction.atomic
  def apply_stock_change(
      *,
      organization,
      product,
      warehouse,
      quantity,            # signed Decimal: positive adds, negative removes
      movement_type,
      user,
      reason="",
      note="",
      reference_type="",
      reference_id=None,
      idempotency_key=None,
  ) -> StockMovement:
      ...
  ```

  Steps inside, in this order:

  1. Validate: `quantity` is a non-zero `Decimal` with at most 3 decimal places; `product.organization_id`, `warehouse.organization_id` and `organization.id` are equal; product and warehouse are active.
  2. Make sure the balance row exists: `InventoryBalance.objects.get_or_create(...)` with quantity 0. The unique constraint makes this safe when two requests create it at the same time.
  3. Lock it: `InventoryBalance.objects.select_for_update().get(pk=balance.pk)`.
  4. Compute `new_quantity = balance.quantity + quantity`. If it is negative, raise `InsufficientStockError` with `available` and `requested` in `details`.
  5. Save the balance (`update_fields=["quantity", "updated_at"]`).
  6. Create the `StockMovement` with `balance_after=new_quantity`.
  7. Return the movement.

- Thin wrappers for readability: `increase_stock(...)` and `decrease_stock(...)`, which take a positive quantity and call `apply_stock_change`.
- `apply_stock_changes(changes: list)`: applies several changes in one transaction. It sorts them by `(product_id, warehouse_id)` before locking.

Rules

- Balance and movement are written in the same transaction. If creating the movement fails, the balance change is rolled back.
- When several rows are locked in one transaction, they are always locked in the same order. Two transactions that lock rows in opposite orders can deadlock.
- No other module writes `InventoryBalance.quantity` or creates a `StockMovement`.

Tests (`test_services.py`)

- `test_increase_creates_balance_when_missing`
- `test_increase_adds_to_existing_balance`
- `test_decrease_reduces_balance`
- `test_decrease_more_than_available_raises_and_changes_nothing`
- `test_decrease_without_balance_row_raises_insufficient_stock`
- `test_zero_quantity_rejected`
- `test_product_and_warehouse_from_different_organizations_rejected`
- `test_inactive_product_rejected`
- `test_movement_records_balance_after_and_user`
- `test_failure_after_balance_update_rolls_back` (mock `StockMovement.objects.create` to raise; the balance is unchanged; required scenario 10)
- `test_sum_of_movements_equals_balance` (after a random sequence of changes)
- `test_apply_stock_changes_is_all_or_nothing`

Learn

- `select_for_update()` adds `FOR UPDATE` to the SQL. PostgreSQL makes other transactions that want the same row wait until this transaction ends. It only works inside `transaction.atomic()`.
- The lock is on the balance row, which is why the row must exist before locking (step 2).

---

### Commit 5.3 — `feat(inventory): add stock adjustment endpoint with idempotency`

Why: networks fail. A client that does not receive a response will retry, and a retried adjustment must not be applied twice.

Changes

- `apps/inventory/services.py`: `adjust_stock(*, organization, user, product, warehouse, quantity, reason, note, idempotency_key)`.
  - If a movement with this `(organization, idempotency_key)` exists, return it with a flag `created=False`.
  - Otherwise call `apply_stock_change`. `INITIAL_STOCK` maps to movement type `INITIAL` and requires a positive quantity; other reasons map to `ADJUSTMENT`.
  - If the insert hits the unique constraint because a parallel request with the same key won, catch `IntegrityError`, load the existing movement and return it.
- `AdjustmentSerializer` (input), `StockMovementSerializer` (output), `AdjustmentView` at `POST inventory/adjustments/`.
- `common/schema.py`: `IDEMPOTENCY_HEADER`.
- Swagger tag `Inventory`, examples for an increase and a decrease, responses `201`, `200`, `400`, `409`.

Rules

- Role: MANAGER and above.
- First request returns `201`; a repeat with the same key returns `200` with the same movement and does not change stock.
- The key is optional. Without it every request is applied.
- `INITIAL_STOCK` is rejected when the product already has movements in that warehouse (`400`, code `initial_stock_exists`).

Tests (`test_adjustments_api.py`)

- `test_manager_can_increase_stock`
- `test_decrease_below_zero_returns_409_with_details`
- `test_operator_cannot_adjust`
- `test_same_idempotency_key_applies_once`
- `test_different_keys_apply_twice`
- `test_initial_stock_only_once_per_product_and_warehouse`
- `test_product_from_other_organization_rejected`
- `test_adjustment_requires_reason`

Verify: in Swagger UI, send the same adjustment twice with the same `Idempotency-Key` and check the balance in the next commit's endpoint or in the admin.

---

### Commit 5.4 — `feat(inventory): add balance and movement history APIs`

Changes

- `selectors.py`: `balance_list(organization)` and `movement_list(organization)` with `select_related("product", "product__unit", "warehouse", "created_by")`.
- `InventoryBalanceViewSet` (read-only: list, retrieve) at `inventory/`; `StockMovementViewSet` (read-only list) at `inventory/movements/`.
- `filters.py`: balances by `warehouse`, `product`, `category`, `in_stock`; movements by `product`, `warehouse`, `movement_type`, `reference_type`, `reference_id`, `created_after`, `created_before`.
- Default ordering of movements: newest first.

Rules

- These endpoints are read-only. `POST`, `PATCH` and `DELETE` return `405`.
- All members may read.

Tests

- `test_balances_filtered_by_warehouse`
- `test_balances_only_for_current_organization`
- `test_movements_filtered_by_product_and_date_range`
- `test_movements_are_read_only` (405 for write methods)
- `test_movement_list_query_count_is_constant`

---

### Commit 5.5 — `feat(inventory): add inventory summary and low-stock endpoints`

Why: your first aggregation queries. The database sums the rows; Python does not loop over them.

Changes

- `selectors.py`:
  - `inventory_summary(organization)`: products annotated with `total_quantity = Coalesce(Sum("inventorybalance__quantity"), 0)`.
  - `low_stock_products(organization)`: the same queryset filtered with `total_quantity__lt=F("minimum_stock")`, active products only.
- Views at `inventory/summary/` and `inventory/low-stock/`, paginated, with search by product name and SKU.

Rules

- A product with no balance rows has total 0 and appears in the summary.
- A product with `minimum_stock = 0` is never low on stock.
- Low stock compares the total across all warehouses, not each warehouse separately.

Tests

- `test_summary_sums_across_warehouses`
- `test_summary_includes_products_without_stock`
- `test_low_stock_lists_products_below_minimum`
- `test_low_stock_excludes_inactive_products`
- `test_low_stock_excludes_products_with_zero_minimum`

Learn: `annotate`, `Sum`, `Coalesce`, `F`. Print the SQL and find the `GROUP BY`.

---

### Commit 5.6 — `test(inventory): add concurrency tests for stock operations`

Why: the tests so far run one request at a time, so they would pass even without the lock. These tests run real parallel transactions and prove the lock works.

Changes

- `apps/inventory/tests/test_concurrency.py`
- `pyproject.toml`: register a `concurrency` marker.

How to write them

- Mark with `@pytest.mark.django_db(transaction=True)`. Normal tests wrap everything in one transaction, which would hide the other thread's work.
- Start N threads with `threading.Thread`, release them together with a `threading.Barrier`, and call `django.db.connections.close_all()` at the end of each thread function.
- Collect each thread's result (success or the exception class) in a list.

Tests

- `test_two_concurrent_decreases_do_not_oversell`: stock 10, two threads each decrease 10. Exactly one succeeds, one raises `InsufficientStockError`, final balance 0 (required scenario 9).
- `test_many_concurrent_decreases`: stock 10, twenty threads each decrease 1. Exactly ten succeed, balance 0, ten movements.
- `test_concurrent_first_increase_creates_single_balance_row`: no balance row, five threads increase by 1. One row, quantity 5.
- `test_concurrent_adjustments_with_same_idempotency_key_apply_once`
- `test_invariant_holds_after_concurrent_mixed_operations`: sum of movements equals balance.

Verify

```bash
pytest -m concurrency -v
```

Then do the experiment once: temporarily remove `.select_for_update()` from the service, run the tests again and watch them fail. Put it back. This is the best way to believe the lock matters.

---

### Commit 5.7 — [FE] `feat(frontend): add inventory, movement history and adjustment pages`

Changes

- `src/features/inventory/`: balances page (filters: warehouse, category; search), summary tab, low-stock page with a count badge in the sidebar, movements page (filters: product, warehouse, type, date range), adjustment form.
- The adjustment form generates an `Idempotency-Key` (`crypto.randomUUID()`) when it opens and reuses it if the user submits again after a network error.
- Movement types and adjustment reasons are translated; positive and negative quantities are styled differently and always show a sign.
- `errors.json`: `insufficient_stock` (with available and requested values from `details`), `initial_stock_exists`.
- Locale files `inventory.json`.

Verify

- Register initial stock, decrease it, and see both movements with correct balances after each.
- A decrease larger than the stock shows the translated message with the available quantity.
- The adjustment button is hidden for OPERATOR and VIEWER.

---

## Finish the phase and release v1.0.0

```bash
git checkout develop
git merge --no-ff feature/inventory -m "merge: phase 5 inventory engine"
git checkout main
git merge --no-ff develop -m "release: v1.0.0"
git tag -a v1.0.0 -m "Core inventory management"
git checkout develop
```

Version 1.0 is a usable system: users, organizations, roles, catalog, stock, adjustments, history and basic reports.

Questions to answer before moving on

- What exactly does `select_for_update()` lock, and until when?
- Why must the balance row exist before it can be locked?
- What is the difference between the lock and the idempotency key? Which problem does each solve?
- Why is `balance >= 0` also a database constraint when the service already checks it?
