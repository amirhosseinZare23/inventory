# Phase 13 — User Guide: In-App Tour and Manuals

Goal: a new user learns the application without help. The frontend offers a guided tour in Persian and English, and a printable user manual exists in both languages as PDF and Word (DOCX).

Branch: `feature/user-guide`.

This phase is frontend and documentation only; the backend does not change.

---

### Commit 13.1 — `feat(frontend): add guided tour of the interface`

Changes

- `src/features/tour/steps.ts`: the ordered list of tour steps. Each step has an id, an optional `target` (the value of a `data-tour` attribute on the page), optional `roles` (like `navigation.ts`), and its text comes from the `tour` namespace (`steps.<id>.title`, `steps.<id>.body`).
- `src/features/tour/Tour.tsx`: the tour overlay.
  - Dims the page and highlights the target element; a card next to it shows the title, the text, *Step x of n*, and the buttons *Back*, *Next* / *Finish* and *Skip tour*.
  - A step without a target is shown as a centered card (welcome and finish).
  - Steps whose role does not match, or whose target is not on the page, are left out.
  - Placement follows the reading direction: in Persian (RTL) the card opens to the left of the sidebar, in English to the right.
  - `Escape` closes the tour; the *Next* button receives focus so the keyboard works; the card is a `role="dialog"`.
  - Recomputes its position on resize and scroll.
- `src/features/tour/useTour.ts`: open/close state; starts automatically the first time a user reaches the dashboard and remembers in `localStorage` (`tour.completed`) that it was finished or skipped. Storage errors are ignored.
- `AppLayout.tsx`: `data-tour` attributes on the sidebar, menu items, organization switcher, language switcher, notifications and profile link; a *Tour* button in the header starts the tour again at any time.
- `HomePage.tsx`: `data-tour="dashboard-cards"` on the cards.
- `src/locales/{fa,en}/tour.json`: every text of the tour in both languages.

Rules

- No text in the components: everything comes from `tour.json`; `npm run i18n:check` must pass.
- No new dependency: positioning is done with `getBoundingClientRect` and logical CSS.
- The tour only shows things; it never clicks buttons or changes data.

Tests (`src/features/tour/Tour.test.tsx`)

- Starts on the welcome step and moves forward and back.
- Skips steps whose target is missing and steps the role is not allowed to see.
- *Skip tour* and *Finish* close it and set `tour.completed`; it does not start again automatically.
- Shows Persian text when the language is `fa` and English when it is `en`.

Verify

```bash
cd frontend
npm run lint && npm run typecheck && npm run i18n:check && npm run test && npm run build
```

Manual: open http://localhost:8080 in a private window, log in; the tour starts. Finish it, reload: it does not start. Press *Tour* in the header: it starts again. Switch to English and repeat. Log in as a viewer: the audit and members steps are absent.

---

### Commit 13.2 — `docs: add user manual in Persian and English with PDF and DOCX builds`

Changes

- `docs/user-manual/en.md` and `docs/user-manual/fa.md`: the user manual, same structure in both languages: getting started, roles, screen tour, dashboard, catalog, inventory, purchases, sales, transfers, reports, administration, a guided walkthrough with the grocery sample data, tips and troubleshooting. Persian uses the same terms as the interface (`frontend/src/locales/fa/`).
- `docs/user-manual/manual.css`: print styles; Vazirmatn for Persian, right-to-left layout, A4 pages, page numbers (Persian digits in the Persian manual).
- `scripts/capture-screenshots.mjs`: takes the screenshots in `docs/user-manual/images/{fa,en}/` from a running stack with the grocery sample data. It drives headless Chrome through the DevTools protocol (no npm package), logs in through the API, and paces its logins and token refreshes to stay under the auth rate limit.
- `scripts/build-manual.py` (standard library only): builds `docs/user-manual/build/user-manual-{en,fa}.{pdf,docx}`.
  - PDF: `pandoc` to standalone HTML, then headless Chrome `--print-to-pdf`.
  - DOCX: `pandoc` (`dir: rtl` for Persian), then a post-processing step for what pandoc 2.5 gets wrong or leaves out: properties in schema order (Word is strict about it), real table grids at full width, A4 pages, right-to-left tables and the Vazirmatn font for Persian.
- The built files are committed so a user can download them without tools.
- `README.md`: a *User manual* section linking the four files.

Rules

- The Persian manual is a documentation exception to the "Persian only in the UI" rule, because it is user-facing material for Persian users; all file names, the script and comments stay in English.
- The manual describes what the application does now; button names match the translation files exactly.

Verify

```bash
node scripts/capture-screenshots.mjs     # stack running with seed_grocery loaded
python3 scripts/build-manual.py
ls -l docs/user-manual/build/
```

Open each PDF and DOCX: Persian pages read right to left with Persian digits in the text, tables are not cut, headings appear in the outline.

---

## Finish the phase

```bash
git checkout develop
git merge --no-ff feature/user-guide -m "merge: phase 13 user guide"
```
