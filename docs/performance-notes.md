# Performance Notes

Measured with `python manage.py seed_demo --products 2000 --movements-per-product 6` (2,000 products, 3 warehouses, 12,000 stock movements) on PostgreSQL 16, after `ANALYZE`. Plans were read with `QuerySet.explain(analyze=True)`.

## Query counts

Every list and report endpoint runs a fixed number of queries, whatever the number of rows (`tests/integration/test_query_counts.py`). The tools:

- `select_related` for foreign keys shown in the response (product, warehouse, supplier...).
- `prefetch_related` with `Prefetch` for order lines.
- Totals computed by the database with `annotate`/`aggregate` (`Sum`, conditional `Sum(..., filter=Q(...))`, `Coalesce`), never by looping in Python.

## Queries examined

| Query | Before | After | Change |
|---|---|---|---|
| Movement history, newest 20 of an organization | 51.0 ms: sequential scan of all 12,000 movements + top-N sort | 0.27 ms: index scan of `inventory_movement_recent`, stops after 20 rows | Added index `(organization, -created_at, -id)` |
| Movement history of one product | 0.2 ms: index `inventory_movement_history` | unchanged | — |
| Balance list, ordered by product and warehouse name | 8.1 ms: scan of 2,000 balances + sort on joined names | unchanged | Sorting by columns of two joined tables cannot use one index; acceptable at this size |
| Low-stock products | 6.8 ms: aggregate over all balances | unchanged | An aggregate must read every balance of the organization; acceptable |
| Audit log page | index-friendly | unchanged | Index `(organization, -created_at)` exists |

## Rules kept

- Every index added has a query that needs it (above).
- The balance cache (`InventoryBalance`) makes "how much is in stock" one indexed lookup instead of summing movements.
- Stock data is never cached in Redis; only categories and the dashboard summary are (see `common/cache.py`).

## When data grows

- If the balance list gets slow, sort by product ID by default, or keep a denormalized product name on the balance.
- If the low-stock query gets slow, keep a per-product total (updated by the inventory service in the same transaction) instead of aggregating on every request.
