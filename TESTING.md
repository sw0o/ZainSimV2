# Testing

| Suite | Command (from the project folder) |
| --- | --- |
| Content | `.venv/bin/python content/authoring/build.py` |
| Backend | `cd backend && ../.venv/bin/pip install -q -r requirements-dev.txt && ../.venv/bin/python -m pytest` |
| Frontend units | `cd frontend && npm test` |
| Types | `cd frontend && npm run typecheck` |
| Browser | `cd e2e && npm ci && npx playwright install chromium && npx playwright test --trace off` |
| macOS scripts | `./Check-ZainSim.command` |
| Lint (bug-class rules) | `.venv/bin/pip install ruff && .venv/bin/ruff check .` |

## Continuous integration
`.github/workflows/ci.yml` runs on every pull request and on pushes to `main`:
- **Backend** on Python 3.11 and 3.13: ruff (undefined names, broken format strings, syntax newer than 3.11), `content/authoring/build.py` (fails on any bank error, and fails if the committed `content/bank` differs from what the sources build), then pytest.
- **Frontend**: typecheck, Vitest, production build.
- **Browser**: Playwright against a fresh server; screenshots and failure context are uploaded as the `e2e-screenshots` artifact. Look at them after interface changes.

In a cloud container with a preinstalled Chromium, run Playwright with `PW_CHROMIUM=/opt/pw-browsers/chromium`.

Extra backend suites: `test_cli_robustness.py` runs every simulator command pattern from each mode and fails on any Python exception; `test_bank_integrity.py` checks every bank item (including the extra pool) and grades every objective key; `test_scoring_properties.py` checks scoring, grading and mastery rules on random inputs with fixed seeds.

Tests use temporary databases and port 3100; they never touch `data/`. Browser screenshots are written to `e2e/screenshots/`. `e2e/a11y.spec.ts` runs axe (WCAG A/AA) on every screen in both themes and walks the main tasks with the keyboard only; see `docs/ACCESSIBILITY.md`.

Coverage: authentication, session persistence, guards, key secrecy for all 360 tasks, trial blueprint, every type (mouse, keyboard and terminal), autosave and lost connection, duplicates, event order, active-time cap, pause/resume, exam rules, forward-only, expiry with and without a client, immutability, assisted and repeat labels, export, backup, hand-calculated scores, partial credit, rubrics, every diagnostic label, segments, benchmarks, cross-trial validation, retests, lab replay, reset, isolation, simulator behaviour, migrations, versioning, and solving all 360 tasks through the API with their reference solutions.

Not covered: many concurrent users, PostgreSQL, Safari and Firefox, screen-reader testing by a person, a real 240-minute sitting.
