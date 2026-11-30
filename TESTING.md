# Testing

| Suite | Command (from the project folder) |
| --- | --- |
| Content | `.venv/bin/python content/authoring/build.py` |
| Backend | `cd backend && ../.venv/bin/pip install -q -r requirements-dev.txt && ../.venv/bin/python -m pytest` |
| Frontend units | `cd frontend && npm test` |
| Types | `cd frontend && npm run typecheck` |
| Browser | `cd e2e && npm ci && npx playwright install chromium && npx playwright test --trace off` |
| macOS scripts | `./Check-ZainSim.command` |

Tests use temporary databases and port 3100; they never touch `data/`. Browser screenshots are written to `e2e/screenshots/`. `e2e/a11y.spec.ts` runs axe (WCAG A/AA) on every screen in both themes and walks the main tasks with the keyboard only; see `docs/ACCESSIBILITY.md`.

Coverage: authentication, session persistence, guards, key secrecy for all 360 tasks, trial blueprint, every type (mouse, keyboard and terminal), autosave and lost connection, duplicates, event order, active-time cap, pause/resume, exam rules, forward-only, expiry with and without a client, immutability, assisted and repeat labels, export, backup, hand-calculated scores, partial credit, rubrics, every diagnostic label, segments, benchmarks, cross-trial validation, retests, lab replay, reset, isolation, simulator behaviour, migrations, versioning, and solving all 360 tasks through the API with their reference solutions.

Not covered: many concurrent users, PostgreSQL, Safari and Firefox, screen-reader testing by a person, a real 240-minute sitting.
