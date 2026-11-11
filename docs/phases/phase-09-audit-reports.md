# Phase 9 — Audit Log and Reports

Goal: record who did what, and answer business questions with aggregation queries.

Branch: `feature/audit-reports`.

Endpoints: `docs/02-api-design.md` section 10. Model: `AuditLog` in `docs/01-database-design.md` section 9.

---

### Commit 9.1 — `feat(audit): add audit log model and recording service`

Why: stock movements say what happened to stock. The audit log says what users did to anything: who approved an order, who changed a role, who changed a price.

Changes

- `apps/audit/`: `AuditLog` model (append-only, same immutability approach as `StockMovement`), read-only admin, factory, migration.
- `apps/audit/services.py`: `record(*, organization, actor, action, resource, changes=None, metadata=None)`. `resource` is a model instance; the function stores its type name and id.
- `apps/audit/context.py` and a small middleware that keep the request's IP address and user agent in a `contextvars.ContextVar`, so services can record them without receiving the request object.
- Calls to `record(...)` added inside the existing services, within the same transaction as the change:
  - organizations: member added, role changed, member removed
  - products: created, updated (before and after of changed fields), deactivated. Move these writes into small service functions if they are still in the viewset.
  - inventory: stock adjustment (before and after quantity)
  - purchases: submitted, approved, rejected, cancelled, received
  - sales: confirmed, dispatched, cancelled
  - transfers: shipped, received, cancelled
- `apps/audit/actions.py`: the action names as constants.

Rules

- The audit row is written in the same transaction as the change. If the change rolls back, so does the audit row.
- Recording is explicit calls in services, not Django signals. Signals hide control flow and do not know the acting user.
- `changes` contains only the fields that changed, as `{"before": {...}, "after": {...}}`. Never store passwords or tokens.
- Audit rows cannot be updated or deleted.

Tests

- `test_record_stores_actor_resource_and_changes`
- `test_audit_log_is_immutable`
- `test_stock_adjustment_writes_audit_with_before_and_after`
- `test_purchase_approval_writes_audit`
- `test_member_role_change_writes_audit`
- `test_audit_is_rolled_back_when_operation_fails`
- `test_product_update_records_only_changed_fields`

---

### Commit 9.2 — `feat(audit): add audit log API`

Changes

- `AuditLogViewSet` (read-only list and retrieve) at `audit-logs/`, filters `actor`, `action`, `resource_type`, `resource_id`, `created_after`, `created_before`, newest first, `select_related("actor")`.
- Swagger tag `Audit`.

Rules: OWNER and ADMIN only. Read-only.

Tests

- `test_admin_can_list_audit_logs`
- `test_manager_cannot_list_audit_logs`
- `test_filter_by_resource`
- `test_only_current_organization_logs`
- `test_write_methods_return_405`

---

### Commit 9.3 — `feat(reports): add inventory valuation and stock movement reports`

Why: reports are where you practice `annotate`, `aggregate`, `Sum`, `F` expressions and grouping, and where you check that the database does the work.

Changes

- `apps/reports/` (no models yet): `selectors.py`, `serializers.py`, `views.py` (`APIView` subclasses using `OrganizationScopedMixin`), `urls.py`.
- `inventory_valuation(*, organization, warehouse=None)`: per product: quantity, purchase price, value (`quantity * purchase_price`); plus totals per warehouse and a grand total.
- `stock_movement_report(*, organization, date_from, date_to, warehouse=None)`: per product: total in (sum of positive quantities), total out (sum of negative quantities), net, using conditional aggregation (`Sum(..., filter=Q(...))`).
- Swagger tag `Reports`; query parameters documented with `OpenApiParameter`; explicit response serializers.

Rules

- Roles: OWNER, ADMIN, MANAGER, VIEWER. OPERATOR gets `403`.
- Valuation uses each product's current `purchase_price`. This is a simple method; FIFO or weighted average costing is out of scope.
- `date_to` is inclusive. `date_from` after `date_to` returns `400`.
- Each report runs a fixed, small number of queries regardless of data size.

Tests

- `test_valuation_multiplies_quantity_by_purchase_price`
- `test_valuation_totals_per_warehouse_and_overall`
- `test_valuation_filtered_by_warehouse`
- `test_movement_report_separates_in_and_out`
- `test_movement_report_respects_date_range`
- `test_operator_cannot_view_reports`
- `test_viewer_can_view_reports`
- `test_report_query_count_is_constant`

---

### Commit 9.4 — `feat(reports): add purchase and sales reports`

Changes

- `purchase_report(*, organization, date_from, date_to)`: number of orders and received value per supplier; top 10 products by received quantity.
- `sales_report(*, organization, date_from, date_to)`: number of dispatched orders and value per customer; top 10 products by dispatched quantity.
- Views at `reports/purchases/` and `reports/sales/`.

Rules

- Purchase figures count received quantities only. Sales figures count dispatched orders only. Drafts and cancelled orders are excluded.
- The date range applies to the receiving and dispatch time.

Tests

- `test_purchase_report_counts_only_received_quantities`
- `test_sales_report_counts_only_dispatched_orders`
- `test_top_products_are_ordered_and_limited`
- `test_reports_respect_date_range`
- `test_reports_isolated_per_organization`

---

### Commit 9.5 — [FE] `feat(frontend): add dashboard, report pages and audit log page`

Changes

- `src/features/reports/`: dashboard as the home page (total inventory value, number of low-stock products, recent movements, open purchase and sales orders), valuation page, movement report page with a date range, purchase and sales report pages with top-product tables.
- `src/features/audit/`: audit log table with filters; a details drawer showing before and after values.
- Date range picker that works with the Jalali calendar in `fa` and sends ISO dates to the API.
- Audit action names translated by key. Locale files `reports.json`, `audit.json`.

Verify

- The dashboard numbers match what the API returns in Swagger UI.
- OPERATOR does not see report pages; MANAGER does not see the audit page.

---

## Finish the phase and release v2.0.0

```bash
git checkout develop
git merge --no-ff feature/audit-reports -m "merge: phase 9 audit and reports"
git checkout main
git merge --no-ff develop -m "release: v2.0.0"
git tag -a v2.0.0 -m "Business operations"
git checkout develop
```
