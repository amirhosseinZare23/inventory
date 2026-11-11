# Phase 10 — Background Tasks, Notifications, Exports and Caching

Goal: move slow work out of the request, notify users about low stock, export reports to Excel and cache data that is read often and changes rarely.

Branch: `feature/async`.

Endpoints: `docs/02-api-design.md` section 11. Models: `Notification`, `ReportExport`.

```text
API request -> create task -> Redis (queue) -> Celery worker -> does the work -> stores result
Celery beat -> schedules periodic tasks into the same queue
```

---

### Commit 10.1 — `chore(celery): add Redis, Celery worker and beat`

Changes

- `requirements/base.txt`: `celery`, `redis` (pinned). Install.
- `config/celery.py` and `config/__init__.py` (standard Celery-with-Django setup, `autodiscover_tasks()`).
- Settings: `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` from `REDIS_URL`; `CELERY_TASK_ACKS_LATE = True`; `CELERY_TASK_TIME_LIMIT`. In `test.py`: `CELERY_TASK_ALWAYS_EAGER = True` and `CELERY_TASK_EAGER_PROPAGATES = True` so tasks run inline in tests.
- `docker-compose.yml`: services `redis` (`redis:7-alpine`), `worker` (`celery -A config worker -l info`), `beat` (`celery -A config beat -l info`), both built from the backend image.
- `.env.example`: `REDIS_URL=redis://localhost:6379/0`.
- `common/tasks.py`: a `ping` task used only to verify the setup.
- `HealthView`: also reports Redis status.

Tests

- `test_ping_task_runs`
- `test_health_reports_redis`

Verify

```bash
docker compose up -d redis worker beat
docker compose exec backend python manage.py shell -c "from common.tasks import ping; print(ping.delay().get(timeout=5))"
docker compose logs worker      # shows the task received and succeeded
```

---

### Commit 10.2 — `feat(notifications): add low-stock notifications`

Changes

- `apps/notifications/`: `Notification` model, serializer, viewset (list, `unread-count`, `read`, `read-all`), factory, migration. Swagger tag `Notifications`.
- `apps/notifications/services.py`: `notify(*, organization, recipients, type, params)`.
- `apps/notifications/tasks.py`: `send_low_stock_notification(product_id)`: recomputes the product's total; if it is still below `minimum_stock`, creates a `LOW_STOCK` notification for every active OWNER, ADMIN and MANAGER of the organization with `params = {"product_id", "sku", "name", "total", "minimum"}`.
- `apps/inventory/services.py`: after a decrease, if the product's total went from at-or-above the minimum to below it, schedule the task with `transaction.on_commit(lambda: send_low_stock_notification.delay(product.id))`.
- A daily beat task `send_low_stock_digest` that notifies about products still below the minimum (one notification per organization listing the count).

Rules

- The task is scheduled with `transaction.on_commit`. If the transaction rolls back, no task is sent; and the worker never runs before the data is committed.
- A notification is sent when the level is crossed, not on every decrease while already low.
- Users see only their own notifications in the selected organization.
- The backend stores `type` and `params` only. The frontend builds the Persian or English sentence.

Tests

- `test_crossing_minimum_creates_notifications_for_managers_and_above`
- `test_no_notification_when_already_below_minimum`
- `test_no_notification_when_transaction_rolls_back` (use `django_capture_on_commit_callbacks`)
- `test_user_sees_only_own_notifications`
- `test_mark_as_read_and_unread_count`
- `test_read_all`

Learn: `transaction.on_commit` and why calling `.delay()` directly inside a transaction is a bug (the worker can start before the commit and not find the data).

---

### Commit 10.3 — `feat(reports): add background Excel export`

Changes

- `requirements/base.txt`: `openpyxl`.
- `ReportExport` model and migration; `MEDIA_ROOT` and `MEDIA_URL` settings; `backend/media/` ignored by Git.
- `apps/reports/services.py`: `request_export(*, organization, user, report, filters)` creates the record as `PENDING` and schedules the task on commit.
- `apps/reports/tasks.py`: `generate_export(export_id)`: sets `RUNNING`, builds the workbook from the selectors of phase 9, saves the file, sets `DONE` and `finished_at`, sends an `EXPORT_READY` notification. On an exception sets `FAILED` and re-raises.
- Endpoints `POST reports/exports/` (returns `202`) and `GET reports/exports/{id}/` (includes `file_url` when done).
- `nginx/dev.conf`: `location /media/` proxied to the backend; Django serves media in development.

Rules

- Roles as for reports. A user can read only exports of the selected organization.
- The request returns immediately; it never builds the file in the request.
- Column headers are in English. Accepting a `language` parameter to produce Persian headers is an optional improvement.
- The task is safe to run twice: an export that is already `DONE` is not rebuilt.

Tests

- `test_request_export_returns_202_and_pending_record` (capture on-commit callbacks without executing them)
- `test_task_generates_file_and_marks_done`
- `test_generated_workbook_contains_expected_rows` (open the file with `openpyxl`)
- `test_task_failure_marks_failed`
- `test_task_is_idempotent_for_done_export`
- `test_export_of_other_organization_returns_404`
- `test_operator_cannot_export`

---

### Commit 10.4 — `feat(cache): cache category list and dashboard summary in Redis`

Why: caching trades freshness for speed. It is safe only where slightly old data is acceptable or where you can invalidate reliably.

Changes

- Settings: `CACHES["default"]` uses `django.core.cache.backends.redis.RedisCache` with `REDIS_URL`; `test.py` uses `LocMemCache`.
- `common/cache.py`: key helpers that always include the organization id, for example `org:{id}:categories:v1`.
- Category list: cached per organization; the cache key is deleted in the category create, update and deactivate paths (after commit).
- Dashboard summary (inventory value, low-stock count): cached for 60 seconds per organization, no explicit invalidation.

Rules

- Every cache key contains the organization id. A key without it can leak data between tenants.
- Stock balances, movement lists and anything used to make a stock decision are never cached.
- Cache invalidation runs in `transaction.on_commit`.
- The application works when Redis is unavailable for caching reads: treat cache errors as a miss.

Tests

- `test_category_list_is_served_from_cache_on_second_call` (query count drops to zero for the category query)
- `test_category_cache_invalidated_on_create_update_delete`
- `test_cache_is_isolated_per_organization`
- `test_dashboard_summary_cached_for_ttl`

---

### Commit 10.5 — `feat(products): add bulk product import from CSV` (optional)

Changes

- `POST products/import/` accepts a CSV file (`name, sku, barcode, category, unit, purchase_price, selling_price, minimum_stock`), stores it, returns `202` with an import record.
- `ProductImport` model (`status`, `total_rows`, `created_count`, `errors` JSON) and a task that validates every row with `ProductSerializer` logic, creates valid rows with `bulk_create` in batches, and records row numbers and error codes for invalid rows.
- `GET products/import/{id}/` returns the result.

Rules: an invalid row does not stop the import; duplicate SKUs inside the file and against the database are reported per row; file size is limited (also by `client_max_body_size` in Nginx).

Tests: valid file creates products; mixed file reports row errors and creates the valid rows; other organization's import returns `404`; viewer cannot import.

---

### Commit 10.6 — [FE] `feat(frontend): add notifications and report export`

Changes

- Header bell with unread count (polled every 60 seconds with TanStack Query), dropdown list, mark as read, mark all as read.
- Notification text built from `type` and `params` through i18n, with a link to the product.
- Export button on report pages: starts the export, polls its status, then shows a download link; a failed export shows a translated error.
- Product import page if commit 10.5 was done.
- Locale files `notifications.json`; additions to `reports.json`.

Verify

- Decrease a product below its minimum: within a moment the bell shows a new notification in the active language; switching language changes the sentence.
- Export the valuation report and open the downloaded file.

---

## Finish the phase

Merge `feature/async` into `develop`.

Questions to answer before moving on

- What happens to a task if the worker is stopped when the task is sent? When it is stopped in the middle of the task?
- Why does every cache key contain the organization id?
- Which data in this system must never be cached, and why?
