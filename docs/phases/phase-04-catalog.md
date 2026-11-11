# Phase 4 — Catalog: Warehouses, Products, Suppliers, Customers

Goal: CRUD APIs for the basic records, each isolated per organization, with pagination, filtering, search and ordering.

Branch: `feature/catalog`.

Endpoints: `docs/02-api-design.md` section 5. Models: `docs/01-database-design.md` section 4.

All viewsets in this phase extend `OrganizationScopedViewSet` and all serializers use `OrganizationScopedSerializerMixin` from commit 3.3. Most of the work is models, constraints and tests.

Shared behaviour for every resource in this phase

- `DELETE` sets `is_active=False` and returns `204` (override `perform_destroy`). `Unit` has no `is_active`; deleting a unit that is in use returns `409` with code `in_use` (catch `ProtectedError`).
- List endpoints show active and inactive records; `?is_active=true` filters.
- Uniqueness errors are reported as `400` on the field with code `unique`. Implement them with a serializer validator scoped to the organization, and keep the database constraint as the final guard.
- Roles: see the table in the API design.

Minimum API tests for every resource (write them once as a reusable pattern, then repeat)

- list returns only the current organization's rows
- create sets the organization from the header, not from the body
- retrieve, update and delete of another organization's row return `404`
- viewer can read and cannot write (`403`)
- unauthenticated request returns `401`
- delete deactivates instead of removing the row

---

### Commit 4.1 — `feat(warehouses): add warehouse model and API`

Changes

- `common/models.py`: `TimeStampedModel`, `OrganizationOwnedModel`.
- `apps/warehouses/`: model, admin, serializer, viewset, URLs, factories, migration.
- `filters.py`: `is_active`. Search: `name`, `code`. Ordering: `name`, `code`, `created_at`.
- Swagger tag `Warehouses`.

Rules

- `code` is unique within the organization; two organizations may both have `WH-001`.
- `manager`, when given, must be an active member of the same organization.
- Write access: OWNER and ADMIN.

Tests: the minimum set plus

- `test_code_unique_per_organization`
- `test_same_code_allowed_in_different_organizations`
- `test_manager_must_be_member_of_organization`
- `test_manager_role_cannot_create_warehouse`

---

### Commit 4.2 — `feat(products): add category and unit models and APIs`

Changes

- `apps/products/`: `Category`, `Unit`, serializers, viewsets, URLs (`categories/`, `units/`), factories, migration.
- Category filter: `parent` (use `?parent__isnull=true` for roots), `is_active`.
- Swagger tags `Categories`, `Units`.

Rules

- A category's `parent` belongs to the same organization.
- A category cannot be its own parent or the child of one of its descendants (walk up the parent chain in the serializer's `validate`).
- Deleting a unit used by a product returns `409 in_use`.

Tests: the minimum set for both plus

- `test_category_parent_from_other_organization_is_rejected`
- `test_category_cannot_be_its_own_parent`
- `test_category_cycle_is_rejected`
- `test_delete_unit_in_use_returns_409`

---

### Commit 4.3 — `feat(products): add product model and CRUD API`

Changes

- `Product` model with its constraints and indexes, admin, factory, migration.
- `ProductSerializer`: writable `category` and `unit` IDs; read-only `category_detail` and `unit_detail`.
- `ProductViewSet`, URL `products/`. Swagger tag `Products`, with a request example.

Rules

- SKU is unique within the organization (required scenario 3 of the roadmap). SKU is stored trimmed and upper-case.
- Barcode is unique within the organization when not empty; many products may have an empty barcode.
- Prices and `minimum_stock` cannot be negative: rejected by the serializer (`400`) and by a `CheckConstraint`.
- `category` and `unit` must belong to the same organization and, for category, be active.
- A product is never removed from the database through the API.

Tests

- The minimum set, including `test_user_cannot_access_other_organization_product` (required scenario 1)
- `test_sku_unique_within_organization`
- `test_same_sku_allowed_in_other_organization`
- `test_empty_barcode_can_repeat`
- `test_duplicate_barcode_rejected`
- `test_negative_price_rejected_by_api`
- `test_negative_price_rejected_by_database` (create with the ORM, expect `IntegrityError`)
- `test_category_from_other_organization_rejected`
- `test_delete_deactivates_product`

Learn: validate twice on purpose. The serializer gives a friendly error; the database constraint guarantees the rule even when code bypasses the serializer.

---

### Commit 4.4 — `feat(products): add filtering, search, ordering and query optimization`

Why: list endpoints are where slow queries appear. The N+1 problem (one query for the list, then one more per row for a related object) is the most common performance bug in Django.

Changes

- `apps/products/filters.py`: `ProductFilter` with `category`, `unit`, `is_active`, `min_price`, `max_price` (on `selling_price`).
- `search_fields = ["name", "sku", "barcode"]`, `ordering_fields = ["name", "sku", "selling_price", "created_at"]`, default ordering `name`.
- `apps/products/selectors.py`: `product_list(organization)` returning the queryset with `select_related("category", "unit")`.
- Swagger: confirm that all query parameters appear with descriptions.

Tests

- `test_filter_by_category`
- `test_filter_by_price_range`
- `test_search_matches_name_sku_and_barcode`
- `test_ordering_by_name_descending`
- `test_pagination_page_size_and_maximum`
- `test_product_list_query_count_is_constant` (with `django_assert_num_queries`, the number of queries is the same for 2 and for 20 products)

Verify

```bash
pytest apps/products
```

Then in a Django shell, look at the SQL of the list query (`print(product_list(org).query)`) and find the two joins.

---

### Commit 4.5 — `feat(suppliers): add supplier model and API`

Changes: `apps/suppliers/` with model, admin, serializer, viewset, filters (`is_active`), search (`name`, `email`, `phone`), factory, migration. Swagger tag `Suppliers`.

Rules: name unique within the organization.

Tests: the minimum set plus `test_name_unique_within_organization`, `test_search_by_phone`.

---

### Commit 4.6 — `feat(customers): add customer model and API`

Changes: `apps/customers/`, same shape as suppliers. Swagger tag `Customers`.

Tests: the minimum set plus `test_name_unique_within_organization`.

The two apps are nearly identical on purpose: they are separate business concepts that will diverge (payment terms for suppliers, credit limits for customers). Do not merge them into one model.

---

### Commit 4.7 — [FE] `feat(frontend): add reusable table and form components with warehouse pages`

Changes

- `src/components/`: `DataTable` (columns, loading, empty state, pagination, sort by clicking a header), `SearchInput` (debounced), `FormField`, `Modal`, `ConfirmDialog`, `ActiveBadge`.
- A generic hook pattern for list + create + update + deactivate with TanStack Query.
- `src/features/warehouses/`: list page with search and active filter, create and edit form in a modal.
- Sidebar navigation with translated entries.
- Locale files `warehouses.json`; shared words in `common.json`.

Verify

- Create, edit, search and deactivate a warehouse in both languages.
- As MANAGER, the create button is hidden. Pagination numbers appear in Persian digits in `fa`.

---

### Commit 4.8 — [FE] `feat(frontend): add product, category and unit pages`

Changes

- `src/features/products/`: products list (filters: category, active; search; ordering), product form (category and unit selects, price inputs that accept Persian digits and send Western digits), categories page (shows parent), units page.
- SKU and barcode cells use `dir="ltr"`.
- Locale files `products.json`.

Verify: a duplicate SKU shows the translated `unique` error under the SKU field. Prices are formatted per language.

---

### Commit 4.9 — [FE] `feat(frontend): add supplier and customer pages`

Changes: `src/features/suppliers/` and `src/features/customers/`, built from the shared components. Locale files for both.

Verify: full CRUD for both in both languages.

---

## Finish the phase

Merge `feature/catalog` into `develop`.

Questions to answer before moving on

- What is the difference between `select_related` and `prefetch_related`? Which one would you use for the items of an order?
- Why is the barcode constraint a partial unique constraint (`condition=`)?
- Where is the SKU uniqueness rule enforced, and why in two places?
