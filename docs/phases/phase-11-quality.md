# Phase 11 — Quality: Tests, Performance, Security, Documentation

Goal: raise confidence in the whole system before deployment. Tests were written with every commit; this phase fills the gaps and hardens the application.

Branch: `feature/quality`.

---

### Commit 11.1 — `test: add end-to-end workflow tests`

Why: unit tests check one function. Workflow tests check that the pieces fit: a complete business story through the HTTP API only.

Changes

- `backend/tests/integration/test_workflows.py`. Each test uses only `APIClient` calls, as a frontend would.

Tests

- `test_full_purchase_to_sale_flow`: register, log in, create an organization, warehouse, unit, product, supplier, customer; purchase order -> submit -> approve -> receive; sales order -> confirm -> dispatch; assert the balance, the movement list and the audit log.
- `test_transfer_flow_between_two_warehouses`
- `test_two_organizations_are_fully_isolated`: build data in two organizations; for every list endpoint, each user sees only their own rows; every detail endpoint returns `404` for the other organization's IDs. Drive this from a list of endpoints so new endpoints are easy to add.
- `test_role_matrix`: parametrized over role and endpoint with the expected status from the tables in `docs/02-api-design.md`.

---

### Commit 11.2 — `test: enforce coverage threshold and complete required scenarios`

Changes

- `pyproject.toml`: coverage configuration (`source`, omit migrations and settings), `addopts` gains `--cov --cov-report=term-missing --cov-fail-under=90`.
- `docs/test-scenarios.md`: a table mapping each of the ten required scenarios of the roadmap to the test that covers it. Add any test that is missing.

| # | Scenario | Phase where it was first covered |
|---|---|---|
| 1 | A user cannot access another organization's products | 4.3 |
| 2 | An operator cannot manage organization members | 3.4 |
| 3 | A product SKU cannot be duplicated within an organization | 4.3 |
| 4 | A purchase order cannot increase inventory before receiving | 6.2, 6.3 |
| 5 | A sales order cannot dispatch more than available stock | 7.4 |
| 6 | A transfer cannot use the same source and destination | 8.1, 8.2 |
| 7 | A transfer cannot be received twice | 8.3 |
| 8 | A stock movement cannot be modified after posting | 5.1 |
| 9 | Two simultaneous sales cannot oversell inventory | 5.6, 7.4 |
| 10 | A failed transaction must not partially update inventory | 5.2, 6.4 |

Verify

```bash
pytest          # fails if coverage is below 90%
```

Read the "missing" column of the coverage report and decide for each uncovered line whether it needs a test or is dead code to delete.

---

### Commit 11.3 — `perf: audit queries and add missing indexes`

Changes

- A query-count test for every list endpoint that does not have one yet.
- Run `EXPLAIN ANALYZE` (through `QuerySet.explain(analyze=True)`) on the movement history, low-stock and report queries with a few thousand generated rows. Add indexes where a sequential scan on a large table appears.
- `backend/scripts/seed.py` or a management command `seed_demo` that creates a demo organization with realistic volumes (used here and for manual testing).
- `docs/performance-notes.md`: the queries you examined, before and after.

Rules: no list endpoint has a query count that grows with the number of rows. Every index added has a query that needs it.

---

### Commit 11.4 — `feat(security): add throttling and production security settings`

Changes

- DRF throttling: default rates for anonymous and authenticated users; stricter scoped rates for `auth/token/`, `auth/register/` and `auth/password/reset/`. The exception handler maps throttling to `429` with code `throttled`.
- `config/settings/production.py`: `SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")`, `SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SECURE_HSTS_SECONDS`, `SECURE_CONTENT_TYPE_NOSNIFF`, strict `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS` from the environment (empty by default because the frontend is same-origin).
- Review: every view has explicit permissions; no serializer uses `fields = "__all__"`; no secret has a default.

Tests

- `test_login_is_throttled_after_limit`
- `test_throttled_response_uses_error_format`

Verify

```bash
DJANGO_SETTINGS_MODULE=config.settings.production python manage.py check --deploy
```

Fix or consciously accept every warning; note accepted ones in `docs/decisions.md`.

---

### Commit 11.5 — `docs(api): finalize OpenAPI documentation`

Changes

- Go through `/api/docs/` endpoint by endpoint with the checklist in `docs/03-api-documentation.md` section 8. Add missing summaries, descriptions, examples and error responses.
- Group and order the tags; write a short API description with an "Authentication" and a "Selecting an organization" section (`SPECTACULAR_SETTINGS["DESCRIPTION"]`).
- Compare `docs/02-api-design.md` with the generated schema and correct whichever is wrong.
- Regenerate and commit `schema.yml`.
- `docs/postman.md`: how to import `schema.yml` into Postman and set the environment variables.

Tests

- `test_every_operation_has_summary_and_tag` (load the generated schema and assert it for all paths)
- `test_every_tenant_operation_documents_organization_header`

Verify: a person who has never seen the project can register, log in, create an organization and a product using only Swagger UI.

---

### Commit 11.6 — [FE] `test(frontend): add component tests and translation completeness check`

Changes

- Vitest + React Testing Library + MSW (mock API).
- Tests: language switch changes `dir` and text; login form shows translated API errors; `<Can>` hides content by role; `format.ts` functions for both languages; the adjustment form reuses its idempotency key on retry.
- `scripts/check-i18n.mjs` also reports keys used in code but missing from locale files, and unused keys.
- A pass over all pages in both languages for untranslated text, wrong direction and layout problems; fix what you find.

Verify

```bash
npm run test
npm run i18n:check
```

---

## Finish the phase

Merge `feature/quality` into `develop`.
