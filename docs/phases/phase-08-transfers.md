# Phase 8 — Warehouse Transfers

Goal: move stock from one warehouse to another in two steps, ship and receive, so that goods on the road are neither in the source nor in the destination.

Branch: `feature/transfers`.

Endpoints: `docs/02-api-design.md` section 9. Models: `docs/01-database-design.md` section 8.

```text
DRAFT --ship--> IN_TRANSIT --receive--> RECEIVED
  |                 |
  +--cancel--> CANCELLED <--cancel (stock returns to source)
```

Scope of this version: a transfer is shipped and received completely. Partial receiving and a separate approval step are not implemented.

---

### Commit 8.1 — `feat(transfers): add stock transfer models`

Changes: `apps/transfers/` with `StockTransfer`, `StockTransferItem`, constraints, admin, factories, migration. Numbers use `next_number(key="TR")`.

Rules: source and destination differ (`CheckConstraint`); item quantity is positive; a product appears once per transfer.

Tests

- `test_source_and_destination_must_differ_in_database` (expect `IntegrityError`)
- `test_item_quantity_must_be_positive`
- `test_product_unique_per_transfer`

---

### Commit 8.2 — `feat(transfers): add draft transfer API`

Changes

- `services.py`: `create_transfer`, `update_transfer`.
- Serializers, selectors, `StockTransferViewSet` (list, create, retrieve, partial_update), filters `status`, `source`, `destination`.
- Swagger tag `Transfers`.

Rules

- Same source and destination returns `400` on `destination` with code `same_warehouse` (required scenario 6).
- Both warehouses and all products belong to the organization and are active.
- Creating a draft does not change stock.
- Only `DRAFT` transfers can be edited.

Tests

- `test_create_transfer_returns_draft`
- `test_same_source_and_destination_rejected`
- `test_warehouse_from_other_organization_rejected`
- `test_create_does_not_change_stock`
- `test_patch_non_draft_returns_409`
- `test_viewer_cannot_create`

---

### Commit 8.3 — `feat(transfers): add ship, receive and cancel actions`

Changes

- `services.py`:
  - `ship_transfer`: lock the transfer; status `DRAFT`; `apply_stock_changes` with `TRANSFER_OUT` (negative) on the source for each item; set `IN_TRANSIT`, `shipped_by`, `shipped_at`.
  - `receive_transfer`: lock; status `IN_TRANSIT`; `apply_stock_changes` with `TRANSFER_IN` (positive) on the destination; set `RECEIVED`, `received_by`, `received_at`.
  - `cancel_transfer`: lock; from `DRAFT` just set `CANCELLED`; from `IN_TRANSIT` first `apply_stock_changes` with `TRANSFER_RETURN` (positive) on the source, then set `CANCELLED`.
  - All movements use `reference_type="stock_transfer"` and `reference_id=transfer.id`.
- Actions `ship`, `receive`, `cancel`. Swagger descriptions and `409` responses.

Rules

- Ship and receive by OPERATOR and above; cancel by MANAGER and above.
- Shipping more than the source holds returns `409 insufficient_stock` and changes nothing.
- A transfer cannot be received twice: the second request gets `409 invalid_state` (required scenario 7).
- A received transfer cannot be cancelled.
- A mistake after receiving is corrected by a new transfer in the opposite direction, not by editing history.

Tests

- `test_ship_decreases_source_only`
- `test_receive_increases_destination`
- `test_total_stock_is_unchanged_after_ship_and_receive`
- `test_ship_with_insufficient_stock_returns_409_and_changes_nothing`
- `test_ship_is_atomic_when_second_item_is_short`
- `test_receive_twice_returns_409`
- `test_receive_draft_returns_409`
- `test_cancel_draft_changes_no_stock`
- `test_cancel_in_transit_returns_stock_to_source`
- `test_cancel_received_returns_409`
- `test_movements_reference_the_transfer`
- `test_concurrent_double_receive` (concurrency marker: one success, destination increased once)

Verify in Swagger UI: ship a transfer and check that the product's total in `GET /inventory/summary/` dropped by the shipped quantity while it is in transit, then returned after receiving.

---

### Commit 8.4 — [FE] `feat(frontend): add transfer pages`

Changes

- `src/features/transfers/`: list, create and edit form (source, destination, items with the quantity available in the source), detail page with ship, receive and cancel buttons.
- The destination select excludes the chosen source.
- Locale files `transfers.json`.

Verify: full flow in both languages; cancelling an in-transit transfer shows the returned stock in the movements page.

---

## Finish the phase

Merge `feature/transfers` into `develop`.

Questions to answer before moving on

- Where is the stock while a transfer is `IN_TRANSIT`? How would a report find it?
- Why does cancelling an in-transit transfer create a new movement instead of deleting the `TRANSFER_OUT` movement?
