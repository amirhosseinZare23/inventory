# Phase 0 — Repository

Goal: a Git repository that contains this plan, with the `main` and `develop` branches ready.

The specification work of the original roadmap (requirements, database design, API design) is already done in the reference files of `docs/`. In this phase you read them and put them under version control.

Before you start

- Install Git, Node.js 22 LTS, Docker and Docker Compose. Python 3.11 comes from the existing virtualenv at `/home/amir/projects/dj/dj_env`.
- Read `docs/README.md` and the five reference files.

---

### Commit 0.1 — `chore: initialize repository with project plan`

Why: every later change is a commit, so the repository comes first. The plan is committed so that changes to the design are tracked like code.

Changes

- `git init -b main`
- `.gitignore`: Python (`__pycache__/`, `*.pyc`, `.venv/`, `.pytest_cache/`, `.ruff_cache/`, `htmlcov/`, `.coverage`), Node (`node_modules/`, `dist/`), environment (`.env`), editor folders, `backend/media/`, `backend/staticfiles/`.
- `README.md`: project name, one paragraph description, link to `docs/README.md`. The run instructions are added in commit 1.10.
- `.editorconfig`: UTF-8, LF line endings, 4 spaces for Python, 2 spaces for everything else.
- Existing `CLAUDE.md` and `docs/`.

Verify

```bash
git status            # .env is not listed, docs/ and CLAUDE.md are
git log --oneline     # one commit
```

---

### Commit 0.2 — `docs: record decisions and open questions`

Why: before coding, confirm you agree with the design. Changing a model now costs one line of Markdown; changing it in phase 6 costs migrations.

Changes

- `docs/decisions.md`: a short list of the decisions from `00-conventions.md` section 1 that you want to remember, written in your own words, and any question you still have. One or two sentences each.
- Corrections to the reference files if you decide to change something (for example a different role matrix).

Verify

- You can answer these without looking: Why are `InventoryBalance` and `StockMovement` separate? How does the server know which organization a request is for? What does `DELETE /products/{id}/` do?

After this commit

```bash
git checkout -b develop
```

Optional: create the GitHub repository and push both branches.

```bash
gh repo create inventory --private --source . --remote origin
git push -u origin main develop
```
