# Required Test Scenarios

The roadmap names ten scenarios that the test suite must prove. Each one is covered by at least one test; most are also covered at more than one level (database constraint, service, API).

| # | Scenario | Tests |
|---|---|---|
| 1 | A user cannot access another organization's products | `apps/products/tests/test_products.py::test_user_cannot_access_other_organization_product`, `tests/integration/test_workflows.py::test_two_organizations_are_fully_isolated` (every list and detail endpoint) |
| 2 | An operator cannot manage organization members | `apps/organizations/tests/test_members.py::test_operator_cannot_list_members`, `tests/integration/test_workflows.py::test_members_endpoint_is_admin_only` |
| 3 | A product SKU cannot be duplicated within an organization | `apps/products/tests/test_products.py::test_sku_unique_within_organization` (API), `apps/products/tests/test_import.py::test_mixed_file_reports_row_errors_and_creates_valid_rows` (CSV import) |
| 4 | A purchase order cannot increase inventory before receiving | `apps/purchases/tests/test_api.py::test_create_does_not_change_stock`, `apps/purchases/tests/test_transitions.py::test_actions_do_not_change_stock` |
| 5 | A sales order cannot dispatch more than available stock | `apps/sales/tests/test_dispatch.py::test_dispatch_more_than_available_returns_409_and_changes_nothing`, `apps/sales/tests/test_dispatch.py::test_dispatch_is_atomic_when_second_item_is_short` |
| 6 | A transfer cannot use the same source and destination | `apps/transfers/tests/test_models.py::test_source_and_destination_must_differ_in_database`, `apps/transfers/tests/test_api.py::test_same_source_and_destination_rejected` |
| 7 | A transfer cannot be received twice | `apps/transfers/tests/test_workflow.py::test_receive_twice_returns_409`, `apps/transfers/tests/test_workflow.py::test_concurrent_double_receive` |
| 8 | A stock movement cannot be modified after posting | `apps/inventory/tests/test_models.py::test_movement_cannot_be_updated`, `test_movement_cannot_be_deleted`, `test_movement_queryset_update_and_delete_are_blocked` |
| 9 | Two simultaneous sales cannot oversell inventory | `apps/inventory/tests/test_concurrency.py::test_two_concurrent_decreases_do_not_oversell`, `apps/sales/tests/test_dispatch.py::test_concurrent_dispatch_of_two_orders_for_last_stock` |
| 10 | A failed transaction must not partially update inventory | `apps/inventory/tests/test_services.py::test_failure_after_balance_update_rolls_back`, `apps/purchases/tests/test_receive.py::test_receive_is_atomic`, `apps/audit/tests/test_audit.py::test_audit_is_rolled_back_when_operation_fails` |

## Running them

```bash
cd backend
pytest                      # everything, with the 90% coverage threshold
pytest -m concurrency -v    # only the tests with real parallel transactions
pytest tests/integration    # complete business flows through the API
```

## Proving the lock matters

The concurrency tests fail when the row lock is removed. To see it, temporarily delete `.select_for_update()` from `apply_stock_changes` in `apps/inventory/services.py` and run `pytest -m concurrency`: four of the five inventory concurrency tests fail because stock is oversold or updates are lost. Put the lock back afterwards.
