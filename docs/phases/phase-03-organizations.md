# Phase 3 — Organizations, Memberships and Roles

Goal: multi-tenancy. A user creates organizations, belongs to several with different roles, and every later endpoint is automatically limited to the selected organization and checked against the user's role.

Branch: `feature/organizations`.

Endpoints: `docs/02-api-design.md` section 4. Models: `Organization`, `Membership`.

This phase builds the two pieces of shared code that the rest of the project stands on: tenant resolution and role permissions. Take your time with commit 3.3.

---

### Commit 3.1 — `feat(organizations): add Organization and Membership models`

Changes

- `apps/organizations/` app; models as in `docs/01-database-design.md`; `Role` as `TextChoices`.
- `admin.py`: both models, memberships inline on the organization.
- `tests/factories.py`: `OrganizationFactory`, `MembershipFactory`.
- Migration.

Rules

- A user has at most one membership per organization (`UniqueConstraint`).
- `slug` is unique across all organizations.

Tests (`test_models.py`)

- `test_user_cannot_have_two_memberships_in_one_organization`
- `test_user_can_belong_to_two_organizations_with_different_roles`
- `test_slug_is_unique`

---

### Commit 3.2 — `feat(organizations): add organization API`

Changes

- `services.py`: `create_organization(*, user, name) -> Organization`. In one `transaction.atomic()` block it creates the organization (slug generated from the name, made unique with a numeric suffix) and an `OWNER` membership for the creator.
- `serializers.py`, `views.py` (`OrganizationViewSet`: list, create, retrieve, partial_update), `urls.py` with a DRF router.
- `MeSerializer` (accounts) gains the read-only `memberships` list.
- Swagger tag `Organizations`.

Rules

- The list contains only organizations where the user has an active membership.
- Retrieving an organization the user does not belong to returns `404`.
- Only OWNER and ADMIN may update. Others get `403`.
- `slug` is read-only.

Tests (`test_api.py`)

- `test_create_organization_makes_creator_owner`
- `test_create_is_atomic` (make membership creation fail with a mock, assert no organization exists)
- `test_list_returns_only_my_organizations`
- `test_retrieve_other_organization_returns_404`
- `test_viewer_cannot_update_organization`
- `test_me_includes_memberships`

Learn: `transaction.atomic()` makes several writes succeed or fail together. You will use it in every service that writes more than one row.

---

### Commit 3.3 — `feat(common): add tenant resolution and role-based permissions`

Why: isolation between organizations must not depend on remembering to add a filter in every view. This commit creates a base class that does it, so a new endpoint is safe by default.

Changes

- `common/tenancy.py`
  - `resolve_organization(request)`: reads `X-Organization-ID`; raises `organization_required` (400) when missing or not an integer; loads the user's active membership for that organization with `select_related("organization")`; raises `permission_denied` (403) when there is none or the organization is inactive; returns the membership.
  - `OrganizationScopedMixin` for views: in `initial()` (after authentication) sets `request.membership` and `request.organization`; `get_queryset()` returns `super().get_queryset().filter(organization=request.organization)`; `perform_create()` saves with `organization=request.organization`; `get_serializer_context()` adds the organization.
  - `OrganizationScopedViewSet` = the mixin + `ModelViewSet`.
- `common/permissions.py`
  - Role sets: `ANY_MEMBER`, `OPERATOR_UP`, `MANAGER_UP`, `ADMIN_UP`, `REPORT_ROLES`.
  - `RolePermission`: reads `view.role_map`, a dict from action name to a role set, with a `"default"` entry. Example: `{"default": ANY_MEMBER, "create": MANAGER_UP, "partial_update": MANAGER_UP, "destroy": MANAGER_UP}`. A missing action falls back to `"default"`; a view without `role_map` is denied.
  - Helpers `read_any_write(roles)` that build the common maps.
- `common/serializers.py`: `OrganizationScopedSerializerMixin`. For every `PrimaryKeyRelatedField` whose model has an `organization` field, it restricts the field's queryset to the organization from the serializer context. A foreign ID from another organization then fails validation with `does_not_exist`.
- `common/schema.py`: `ORGANIZATION_HEADER`; the mixin attaches it to all operations so Swagger shows the header input.

Rules

- Tenant endpoints without the header: `400 organization_required`.
- Header pointing to an organization where the user is not an active member, or to one that does not exist: `403 permission_denied` (same response for both).
- An inactive membership is treated as no membership.
- The organization is never taken from the request body.

Tests (`common/tests/test_tenancy.py`, using a small test-only model-less view or the first real viewset once it exists; here, register a dummy viewset over `Membership` in the test URL configuration)

- `test_missing_header_returns_400`
- `test_non_numeric_header_returns_400`
- `test_non_member_returns_403`
- `test_unknown_organization_returns_403`
- `test_inactive_membership_returns_403`
- `test_member_gets_request_organization_set`
- `test_queryset_is_filtered_by_organization`
- `test_role_permission_allows_and_denies_by_action` (parametrized over the five roles)
- `test_view_without_role_map_is_denied`

`conftest.py` gains fixtures used everywhere later: `organization`, `membership_factory`, and `org_client(role)`, which returns an authenticated `APIClient` whose default headers include `X-Organization-ID`.

Learn: DRF calls `initial()` before the handler; it runs authentication, then permissions. `get_queryset()` is the single place where list, retrieve, update and delete get their rows, so filtering there protects all of them.

---

### Commit 3.4 — `feat(organizations): add member management API`

Changes

- `services.py`: `add_member(*, organization, actor, email, role)`, `change_member(*, membership, actor, role=None, is_active=None)`, `remove_member(*, membership, actor)`.
- `MemberViewSet` nested under `organizations/{organization_pk}/members/`. The organization comes from the URL here; the view checks the caller's membership in that organization with the same role sets.
- `common/exceptions.py`: `LastOwnerError` (409, `last_owner`).
- Swagger tag `Organization members`, with role rules in the descriptions.

Rules

- Only OWNER and ADMIN may list, add, change or remove members.
- An ADMIN cannot grant OWNER, and cannot change or remove an OWNER.
- The last active OWNER cannot be removed, deactivated or demoted. The check locks the organization's owner memberships with `select_for_update()` inside a transaction so two simultaneous demotions cannot both pass.
- Adding an email that has no account: `400` on `email`, code `user_not_found`.
- Adding an existing member: `400` on `email`, code `already_member`.
- A user may not change their own role.

Tests

- `test_admin_can_add_member`
- `test_operator_cannot_list_members` (required scenario 2 of the roadmap)
- `test_add_unknown_email_fails`
- `test_add_existing_member_fails`
- `test_admin_cannot_grant_owner`
- `test_admin_cannot_modify_owner`
- `test_last_owner_cannot_be_demoted_or_removed`
- `test_owner_can_transfer_ownership_then_leave`
- `test_member_of_other_organization_gets_404`
- `test_user_cannot_change_own_role`

---

### Commit 3.5 — [FE] `feat(frontend): add organization creation and switcher`

Changes

- `src/features/organizations/`: `OrganizationProvider` (selected organization id in `localStorage`, current role), `OrganizationSwitcher` in the header, `CreateOrganizationPage`.
- `client.ts`: sends `X-Organization-ID` when an organization is selected.
- After login: no organizations -> create page; one -> selected automatically; several -> last used or the first.
- Switching organization clears the TanStack Query cache.
- A `useRole()` hook and a `<Can roles={...}>` component for showing or hiding UI by role.
- Locale files `organizations.json`.

Verify

- A new user is sent to the create page and becomes owner.
- With two organizations, switching changes the header value sent by the browser (check the Network tab).

---

### Commit 3.6 — [FE] `feat(frontend): add member management page`

Changes

- `MembersPage`: table of members, add-member form (email + role), role select per row, remove button with confirmation.
- Role names translated from the glossary.
- The page and its menu entry are visible only to OWNER and ADMIN.
- `errors.json`: `last_owner`, `user_not_found`, `already_member`.

Verify

- Add a second registered user as VIEWER, log in as that user: the Members menu is hidden and calling the page URL directly shows a translated "no permission" state.
- Trying to demote the only owner shows the translated `last_owner` message.

---

## Finish the phase

Merge `feature/organizations` into `develop`.

Questions to answer before moving on

- Where exactly is a queryset limited to the current organization?
- What stops a user from creating a product whose `category` belongs to another organization?
- Why does a non-member get `403` on the header check but `404` on an object lookup?
