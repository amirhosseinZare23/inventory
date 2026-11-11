# Phase 2 — Accounts and Authentication

Goal: a user can register, log in with JWT, refresh and revoke tokens, read and update the profile, and change or reset the password.

Branch: `feature/accounts`.

Endpoints: `docs/02-api-design.md` section 3. Model: `User` in `docs/01-database-design.md`.

Concepts you practice: serializers and validation, generic API views, JWT access and refresh tokens, token blacklist, Django's password validators and reset tokens.

---

### Commit 2.1 — `feat(accounts): add user registration endpoint`

Why: the first real endpoint. It shows the full path of a request: URL -> view -> serializer -> service -> model -> response.

Changes

- `apps/accounts/serializers.py`: `RegisterSerializer` (`email`, `full_name`, `password` write-only), `UserSerializer` (read).
- `apps/accounts/services.py`: `register_user(*, email, full_name, password) -> User`.
- `apps/accounts/views.py`: `RegisterView` (`CreateAPIView`, `permission_classes = [AllowAny]`).
- `apps/accounts/urls.py`, included from `config/api_urls.py`.
- Swagger: tag `Auth`, `auth=[]`, responses `201` and `400`.

Rules

- The password is checked with Django's `validate_password`. Errors are reported on the `password` field.
- A duplicate email (any letter case) returns `400` on `email` with code `unique`.
- The response never contains the password or its hash.
- Registration does not log the user in. The client calls the token endpoint next.

Tests (`apps/accounts/tests/test_register.py`)

- `test_register_creates_user_and_returns_201`
- `test_register_hashes_password`
- `test_register_rejects_duplicate_email_case_insensitive`
- `test_register_rejects_weak_password`
- `test_register_response_has_no_password`

Verify: standard checks, then register a user from Swagger UI.

---

### Commit 2.2 — `feat(accounts): add JWT login, refresh and logout`

Why: JWT lets the API stay stateless. The short-lived access token is sent with each request; the long-lived refresh token gets new access tokens. Blacklisting makes logout real.

Changes

- `config/settings/base.py`: `rest_framework_simplejwt.token_blacklist` in `INSTALLED_APPS`; `JWTAuthentication` as the default authentication class; `SIMPLE_JWT` with `ACCESS_TOKEN_LIFETIME` 15 minutes, `REFRESH_TOKEN_LIFETIME` 7 days, `ROTATE_REFRESH_TOKENS = True`, `BLACKLIST_AFTER_ROTATION = True`, `UPDATE_LAST_LOGIN = True`.
- `apps/accounts/views.py`: `LogoutView` (takes `refresh`, blacklists it, returns `204`).
- `apps/accounts/urls.py`: `auth/token/` (`TokenObtainPairView`), `auth/token/refresh/` (`TokenRefreshView`), `auth/logout/`.
- Migration run for the blacklist tables (no new migration file of your own).
- `conftest.py`: `auth_client` keeps using `force_authenticate`; add a helper that returns real tokens for the tests of this commit.
- Swagger: summaries and tag `Auth` for the three endpoints; token endpoints `auth=[]`.

Rules

- An inactive user cannot obtain a token.
- After logout the refresh token cannot be used again.
- After a refresh, the old refresh token is blacklisted (rotation).
- A wrong password and an unknown email return the same `401` response.

Tests (`apps/accounts/tests/test_auth.py`)

- `test_login_returns_access_and_refresh`
- `test_login_with_wrong_password_returns_401`
- `test_login_is_case_insensitive_on_email`
- `test_inactive_user_cannot_login`
- `test_refresh_returns_new_tokens_and_blacklists_old_refresh`
- `test_logout_blacklists_refresh_token`
- `test_protected_endpoint_requires_token` (use `/users/me/` once it exists, or a test-only view now)

Verify

```bash
python manage.py migrate
pytest apps/accounts
```

In Swagger UI: obtain a token, click **Authorize**, paste the access token. The lock icons close.

---

### Commit 2.3 — `feat(accounts): add current user profile endpoints`

Changes

- `apps/accounts/views.py`: `MeView` (`RetrieveUpdateAPIView`, `get_object` returns `request.user`, methods `GET` and `PATCH`).
- `apps/accounts/serializers.py`: `MeSerializer`: `id`, `email` (read-only), `full_name`, `preferred_language`. The `memberships` field is added in commit 3.2.
- URL `users/me/`. Swagger tag `Users`.

Rules

- `email` cannot be changed through this endpoint.
- `preferred_language` accepts only `fa` or `en`.

Tests (`apps/accounts/tests/test_me.py`)

- `test_me_requires_authentication`
- `test_me_returns_current_user`
- `test_patch_updates_full_name_and_language`
- `test_patch_cannot_change_email`
- `test_patch_rejects_unknown_language`

---

### Commit 2.4 — `feat(accounts): add password change`

Changes

- `PasswordChangeSerializer` (`old_password`, `new_password`), `change_password` service, `PasswordChangeView` at `POST auth/password/change/` returning `204`.

Rules

- A wrong `old_password` returns `400` on that field with code `invalid_password`.
- `new_password` passes `validate_password`.
- After a change, all outstanding refresh tokens of the user are blacklisted, so other sessions must log in again.

Tests (`apps/accounts/tests/test_password.py`)

- `test_change_password_success_allows_login_with_new_password`
- `test_change_password_with_wrong_old_password_fails`
- `test_change_password_rejects_weak_password`
- `test_change_password_blacklists_existing_refresh_tokens`

---

### Commit 2.5 — `feat(accounts): add password reset by email`

Why: reset uses a signed, single-use, time-limited token that Django already provides. No extra table is needed.

Changes

- `request_password_reset(*, email)` service: if an active user exists, builds `uid` (`urlsafe_base64_encode` of the id) and `token` (`default_token_generator.make_token`) and sends an email containing the link `{FRONTEND_URL}/reset-password?uid=...&token=...`.
- `confirm_password_reset(*, uid, token, new_password)` service.
- Views at `POST auth/password/reset/` and `POST auth/password/reset/confirm/`, both `AllowAny`, `auth=[]` in Swagger.
- Settings: `FRONTEND_URL` and `DEFAULT_FROM_EMAIL` from the environment; `PASSWORD_RESET_TIMEOUT` of 1 hour. `.env.example` updated.

Rules

- The request endpoint always returns `200` with the same body, whether or not the email exists. This prevents discovering which emails are registered.
- An invalid or expired token returns `400` with code `invalid_token`.
- A token cannot be used twice (it becomes invalid when the password changes).
- The email text is in English. The reset page itself is translated by the frontend.

Tests

- `test_reset_request_sends_email_for_existing_user` (uses `django.core.mail.outbox`)
- `test_reset_request_for_unknown_email_returns_200_and_sends_nothing`
- `test_reset_confirm_sets_new_password`
- `test_reset_confirm_with_invalid_token_fails`
- `test_reset_token_cannot_be_reused`

Verify: with the development server, request a reset and read the email in the terminal where `runserver` is running (console email backend).

---

### Commit 2.6 — [FE] `feat(frontend): add login, registration and session handling`

Changes

- `npm run gen:api` to refresh the types.
- `src/features/auth/`: `LoginPage`, `RegisterPage`, `AuthProvider` (current user, `login`, `logout`), `RequireAuth` route guard.
- `src/api/client.ts`: request interceptor adds the access token; response interceptor refreshes once on `401` and retries; on failure it logs out.
- `src/api/errors.ts`: converts an API error into translated form errors and a translated general message.
- Locale files `auth.json` in `fa` and `en`.
- Header shows the user's name and a logout button.

Verify (through `http://localhost:8080`)

- Register, then log in. Reload the page: still logged in.
- A wrong password shows a translated message in the active language.
- Field errors from the API (duplicate email, weak password) appear under the right field.
- Opening a protected page while logged out redirects to the login page.
- Logout calls the API and returns to the login page.

---

### Commit 2.7 — [FE] `feat(frontend): add profile, password change and password reset pages`

Changes

- `ProfilePage` (edit `full_name`, language), `ChangePasswordPage`, `ForgotPasswordPage`, `ResetPasswordPage` (reads `uid` and `token` from the URL).
- The language switcher also saves `preferred_language` through `PATCH /users/me/` when logged in; after login the UI switches to the user's saved language.

Verify

- Change the language, log out, log in from a private window: the UI opens in the saved language.
- Full reset flow: request, copy the link from the backend console, set a new password, log in with it.

---

## Finish the phase

Run the standard checks for backend and frontend, then merge `feature/accounts` into `develop`.

Questions to answer before moving on

- Why is the access token short-lived and the refresh token long-lived?
- What does the blacklist table store, and when is a row added?
- Why does the password reset request return `200` for an unknown email?
