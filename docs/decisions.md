# Decisions

Short record of the decisions this project is built on. Each entry says what was decided and why.

## Architecture

- **Modular monolith.** One Django project, one app per business domain. Microservices would add deployment and consistency problems without any benefit at this size.
- **Shared database, rows isolated by organization.** Every tenant-owned table has an `organization` column, and every queryset is filtered by it in one base class (`common/tenancy.py`). Separate databases per tenant would make migrations and reporting much harder.
- **Organization chosen by the `X-Organization-ID` header.** URLs stay short, and one user can switch between organizations without changing routes. The server always checks membership; the header is never trusted on its own.

## Inventory

- **`InventoryBalance` and `StockMovement` are separate.** Movements are the permanent history and can always rebuild the balance; the balance row exists so that "how much is in stock" is one fast lookup, and so there is one row to lock.
- **Movements are immutable.** A wrong movement is corrected with an opposite one, so the history always explains the current balance.
- **Only `apps/inventory/services.py` changes stock.** Every stock change takes a row lock (`select_for_update`) on the balance, so concurrent requests cannot oversell.
- **Idempotency keys for operations clients may retry** (adjustments, receiving). A retried request returns the original result instead of applying the change twice.

## API

- **`DELETE` deactivates business records.** Historical documents reference products, warehouses, suppliers and customers, so they are never removed.
- **Another organization's object is answered with 404**, so IDs cannot be probed.
- **The API never returns Persian text.** It returns stable error codes; the frontend translates them.

## Environment

- **Python 3.11 from the existing virtualenv `/home/amir/projects/dj/dj_env`.** The env is shared with other projects, so only the packages in `backend/requirements/` are installed or pinned. Docker images and CI build a clean environment from the same files.

## Open questions

- Stock reservation for confirmed sales orders is out of scope for now (see the optional extension in phase 7).
- Inventory valuation uses the current purchase price. FIFO or weighted-average costing may be added later.

## Security

- **Throttling.** Login, registration and password reset share a strict per-IP limit (`THROTTLE_AUTH`, 10/min by default). Other requests have generous anonymous and per-user limits. A limited request gets `429` with code `throttled` and a `Retry-After` header.
- **`check --deploy` warning W021 is accepted.** `SECURE_HSTS_PRELOAD` stays off. Submitting a domain to the browsers' HSTS preload list is very hard to undo, so it is a decision for the real production domain, not a default.
