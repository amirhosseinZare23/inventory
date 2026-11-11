# Implementation Plan — Inventory Management System

This directory is the step-by-step plan for building the project with Claude Code. Every step is one Git commit. Each commit lists what changes, the rules it must follow, the tests to write and how to verify the result.

The backend is the main target. Frontend commits are included in each phase so that the UI always matches the API, but they are described briefly.

## How to read this plan

Read the reference files once, in order, before writing code:

| File | What it contains |
|---|---|
| [00-conventions.md](00-conventions.md) | Stack, repository layout, Git workflow, coding rules, the standard checks |
| [01-database-design.md](01-database-design.md) | Every model, its fields, constraints and the ER diagram |
| [02-api-design.md](02-api-design.md) | Every endpoint, who may call it, request and response formats |
| [03-api-documentation.md](03-api-documentation.md) | How Swagger / OpenAPI documentation is produced and kept correct |
| [04-frontend-guide.md](04-frontend-guide.md) | Frontend stack, Persian/English switching, RTL, the Persian glossary |

Then follow the phase files. Do not skip ahead: later phases depend on earlier ones.

| Phase | File | Branch | Result |
|---|---|---|---|
| 0 | [phase-00-repository.md](phases/phase-00-repository.md) | `main` | Git repository with this plan committed |
| 1 | [phase-01-foundation.md](phases/phase-01-foundation.md) | `feature/foundation` | Django + PostgreSQL + Swagger + frontend shell + Nginx running |
| 2 | [phase-02-accounts.md](phases/phase-02-accounts.md) | `feature/accounts` | Registration, JWT login, profile, password flows |
| 3 | [phase-03-organizations.md](phases/phase-03-organizations.md) | `feature/organizations` | Multi-tenancy, memberships, roles |
| 4 | [phase-04-catalog.md](phases/phase-04-catalog.md) | `feature/catalog` | Warehouses, products, categories, units, suppliers, customers |
| 5 | [phase-05-inventory.md](phases/phase-05-inventory.md) | `feature/inventory` | Inventory engine. **Release v1.0.0** |
| 6 | [phase-06-purchases.md](phases/phase-06-purchases.md) | `feature/purchases` | Purchase orders and receiving |
| 7 | [phase-07-sales.md](phases/phase-07-sales.md) | `feature/sales` | Sales orders and dispatch |
| 8 | [phase-08-transfers.md](phases/phase-08-transfers.md) | `feature/transfers` | Transfers between warehouses |
| 9 | [phase-09-audit-reports.md](phases/phase-09-audit-reports.md) | `feature/audit-reports` | Audit log and reports. **Release v2.0.0** |
| 10 | [phase-10-async.md](phases/phase-10-async.md) | `feature/async` | Celery, Redis, notifications, exports, caching |
| 11 | [phase-11-quality.md](phases/phase-11-quality.md) | `feature/quality` | Integration tests, performance, security, final API docs |
| 12 | [phase-12-deployment.md](phases/phase-12-deployment.md) | `feature/deployment` | Production Docker, Nginx, CI. **Release v3.0.0** |

## How each commit is described

```text
### Commit 5.2 — `feat(inventory): add stock change service with row locking`

Why       The reason this step exists and the concept it teaches.
Changes   Files to create or modify.
Rules     Behaviour the code must have. These are the acceptance criteria.
Tests     Test cases to write in this commit.
Verify    Commands to run and things to check by hand.
```

Commits marked **[FE]** are frontend commits. Commits without a mark are backend or infrastructure.

## How to drive Claude Code

Open the repository in Claude Code and work on one commit per request. `CLAUDE.md` in the repository root already tells Claude Code the rules, so the prompt can stay short:

```text
Implement commit 5.2 from docs/phases/phase-05-inventory.md.
```

Claude Code will implement the commit, write its tests, run the checks, explain the change and wait. Read the diff, run the "Verify" steps yourself, and only then answer:

```text
Approved. Commit it.
```

Useful follow-up prompts while you are learning:

```text
Explain select_for_update() using the code you just wrote. What breaks if I remove it?
Show me the SQL that the product list endpoint runs.
Write a failing test for <rule> first, then make it pass.
```

Advice for getting the most out of each step:

- Try to predict the "Changes" list yourself before asking Claude Code to implement it.
- Read every test. The tests state the business rules more precisely than prose does.
- Open Swagger UI after every backend commit and call the new endpoint by hand.
- When a phase is finished, merge it and take a break before starting the next one.

## Progress checklist

Tick each commit when it is merged.

```text
Phase 0   [ ] 0.1  [ ] 0.2
Phase 1   [ ] 1.1  [ ] 1.2  [ ] 1.3  [ ] 1.4  [ ] 1.5  [ ] 1.6  [ ] 1.7  [ ] 1.8  [ ] 1.9  [ ] 1.10
Phase 2   [ ] 2.1  [ ] 2.2  [ ] 2.3  [ ] 2.4  [ ] 2.5  [ ] 2.6  [ ] 2.7
Phase 3   [ ] 3.1  [ ] 3.2  [ ] 3.3  [ ] 3.4  [ ] 3.5  [ ] 3.6
Phase 4   [ ] 4.1  [ ] 4.2  [ ] 4.3  [ ] 4.4  [ ] 4.5  [ ] 4.6  [ ] 4.7  [ ] 4.8  [ ] 4.9
Phase 5   [ ] 5.1  [ ] 5.2  [ ] 5.3  [ ] 5.4  [ ] 5.5  [ ] 5.6  [ ] 5.7   -> tag v1.0.0
Phase 6   [ ] 6.1  [ ] 6.2  [ ] 6.3  [ ] 6.4  [ ] 6.5
Phase 7   [ ] 7.1  [ ] 7.2  [ ] 7.3  [ ] 7.4  [ ] 7.5
Phase 8   [ ] 8.1  [ ] 8.2  [ ] 8.3  [ ] 8.4
Phase 9   [ ] 9.1  [ ] 9.2  [ ] 9.3  [ ] 9.4  [ ] 9.5              -> tag v2.0.0
Phase 10  [ ] 10.1 [ ] 10.2 [ ] 10.3 [ ] 10.4 [ ] 10.5 [ ] 10.6
Phase 11  [ ] 11.1 [ ] 11.2 [ ] 11.3 [ ] 11.4 [ ] 11.5 [ ] 11.6
Phase 12  [ ] 12.1 [ ] 12.2 [ ] 12.3 [ ] 12.4 [ ] 12.5 [ ] 12.6    -> tag v3.0.0
```
