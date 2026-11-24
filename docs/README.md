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
| 13 | [phase-13-user-guide.md](phases/phase-13-user-guide.md) | `feature/user-guide` | In-app tour (fa/en), user manual as PDF and DOCX |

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
Phase 0   [x] 0.1  [x] 0.2
Phase 1   [x] 1.1  [x] 1.2  [x] 1.3  [x] 1.4  [x] 1.5  [x] 1.6  [x] 1.7  [x] 1.8  [x] 1.9  [x] 1.10
Phase 2   [x] 2.1  [x] 2.2  [x] 2.3  [x] 2.4  [x] 2.5  [x] 2.6  [x] 2.7
Phase 3   [x] 3.1  [x] 3.2  [x] 3.3  [x] 3.4  [x] 3.5  [x] 3.6
Phase 4   [x] 4.1  [x] 4.2  [x] 4.3  [x] 4.4  [x] 4.5  [x] 4.6  [x] 4.7  [x] 4.8  [x] 4.9
Phase 5   [x] 5.1  [x] 5.2  [x] 5.3  [x] 5.4  [x] 5.5  [x] 5.6  [x] 5.7   -> tag v1.0.0
Phase 6   [x] 6.1  [x] 6.2  [x] 6.3  [x] 6.4  [x] 6.5
Phase 7   [x] 7.1  [x] 7.2  [x] 7.3  [x] 7.4  [x] 7.5
Phase 8   [x] 8.1  [x] 8.2  [x] 8.3  [x] 8.4
Phase 9   [x] 9.1  [x] 9.2  [x] 9.3  [x] 9.4  [x] 9.5              -> tag v2.0.0
Phase 10  [x] 10.1 [x] 10.2 [x] 10.3 [x] 10.4 [x] 10.5 [x] 10.6
Phase 11  [x] 11.1 [x] 11.2 [x] 11.3 [x] 11.4 [x] 11.5 [x] 11.6
Phase 12  [x] 12.1 [x] 12.2 [x] 12.3 [x] 12.4 [x] 12.5 [x] 12.6    -> tag v3.0.0
Phase 13  [x] 13.1 [ ] 13.2
```
