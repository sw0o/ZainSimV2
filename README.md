# ZainSim

A local CCNA assessment and network engineering simulator: three 240-minute trials (360 tasks) with device consoles, evidence-based grading and skill diagnostics. Covers Jeremy's IT Lab notes, pages 1-204.

1. Double-click **Install-ZainSim.command** (once, and after updates).
2. Double-click **Start-ZainSim.command**. The browser opens `http://localhost:3000`.
3. Create an account. It exists only on this Mac; a forgotten password cannot be recovered.
4. **Stop-ZainSim.command** stops it. **Check-ZainSim.command** reports problems.

If macOS refuses to open a file, Control-click it and choose Open.

## Backup and restore
Settings, **Backup and restore**: *Download backup* saves the whole database (every account, attempt, result and lab history; sign-in sessions are left out) as one `.db` file. *Restore from file* checks a backup (SQLite integrity, ZainSim tables, same database version) and shows what it holds before anything changes. Restoring replaces everything on this Mac for every account and signs everyone out; the data from just before is saved first in `data/backups/pre-restore-*.db`. A backup from another ZainSim version is refused. From Terminal: `python -m zainsim.manage backup [file]` and `python -m zainsim.manage restore <file>` (inside `backend`, with `.venv`).

## Using it as an app, and offline
ZainSim never needs the internet: everything runs on this Mac. In Chrome or Edge choose *Install ZainSim* in the address bar; in Safari choose File, *Add to Dock*. It then opens in its own window. A service worker keeps the interface files, so the window opens even when the server is stopped and says to run Start-ZainSim.command. Questions, labs, answers and results always need the local server running; nothing from the database is stored in the browser. The service worker is only active in the built app (port 3000), not in the Vite dev server.

Device consoles run ZainSim's training simulator, not Cisco IOS. The Lab engine page lists what it does and does not model.

Documentation: `ZAINSIM_MASTER_INSTRUCTIONS.md`, `PROJECT_STATUS.md`, `ARCHITECTURE.md`, `SCORING_SPECIFICATION.md`, `QUESTION_AUTHORING_GUIDE.md`, `TESTING.md`, `CHANGELOG.md`, `docs/DEVELOPMENT_JOURNAL.md`.
