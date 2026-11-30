# Status (updated 2026-12-01)

**Version:** 1.0.1. **Location:** `~/Desktop/ZainSim`, local git repository, no remote.
**Run:** `Start-ZainSim.command` / `Stop-ZainSim.command`, http://localhost:3000. zain asked to stop it on 2026-11-30; start it only when needed or asked.

## Where we stopped
zain approved a full improvement push (2026-11-30, project chat). One session works through the queue in order, with a commit per small step.

## Queue
1. DONE: review of the 191 conceptual questions (`docs/QUESTION_REVIEW.md`). AI review only; still not validated by a second human expert. Six doubtful items listed there.
2. More questions for thinly covered skills. zain's requirement: every exam has at least 120 tasks mixing MCQ and labs, and no two exams look alike.
3. Practical retest tasks.
4. Why-wrong explanations for the remaining options.
5. Lab engine: timers, STP states over time, RIP and EIGRP computation.
6. Interface: smoother, Apple liquid-glass style; topology text size, password recovery, Safari, 240-minute sitting, time estimates.
7. Features that compete with paid products (2-3).

## In progress
Item 2, paused at commit 2dc013e. Done: `content/authoring/extra_lab.py` builds 97 practical tasks (52 config, 36 troubleshoot, 9 labs) into `content/bank/extra.json`; build 0 errors.
Next: (a) `seed.py` does not load `extra.json` yet, so the app does not show these tasks; (b) write knowledge items for the extra pool; (c) exam generator: at least 120 tasks, unseen first, few per `verification.family`; (d) let retests use the practical extra tasks. pytest not rerun after the change to the `saved` check in `labs/checks.py`.
New extra tasks need human review like the rest of the bank.
zain said local work uses plan usage, not the cloud credit. GitHub repo sw0o/ZainSimV2 exists and is PUBLIC; nothing pushed, waiting for zain's answer.

## Desktop app (installer)
ZainSim can be built as a normal desktop app: a window with its own icon, no Terminal and no .command files. Code in `desktop/`.
- What it is: PyInstaller bundles Python, the server, the question bank and the built interface; `desktop/launcher.py` starts the server on a free local port and opens a native window (pywebview: WebKit on macOS, Edge WebView2 on Windows). Closing the window stops it.
- Data: `~/Library/Application Support/ZainSim` (macOS), `%APPDATA%\ZainSim` (Windows). On first start it copies `~/Desktop/ZainSim/data/zainsim.db` if present (copy, not move). A copy of the database is kept in `backups/last-start.db` at each start; log in `zainsim.log`.
- Build on the Mac: `bash desktop/build-mac.sh` gives `dist/ZainSim-<version>-arm64.dmg`. Open it, drag ZainSim to Applications. Built on the same Mac it opens normally.
- Build on Windows: `powershell -ExecutionPolicy Bypass -File desktop\build-windows.ps1` (needs Python 3.11+, Node 20+, Inno Setup 6) gives `dist\ZainSim-Setup-<version>.exe`.
- Build without a Mac or PC: GitHub, Actions tab, "Desktop installers", Run workflow (or push a tag `v1.0.1`). Download from the run's Artifacts. A downloaded app is not signed by Apple or Microsoft: on macOS Control-click > Open the first time (or System Settings > Privacy & Security > Open Anyway); on Windows SmartScreen choose More info > Run anyway.
- The version in the file name comes from `VERSION` in `backend/zainsim/config.py`.
- No Arabic interface: zain said on 2026-11-30 he does not want Arabic language support (the CCNA exam is in English).

## Facts to keep
- Content: 360 trial tasks (46 checked by oracle, 123 by the simulator, 191 author-reviewed), 246 retest items.
- The acceptance criterion "three independently validated trials" is not met.
- Last test runs: pytest 60 passed (1.0.0, backend unchanged since); Vitest 11 and Playwright 5 passed (1.0.1).
- Reference PDF: `~/Desktop/CCNA 200-301 Notes - Jeremys IT Lab.pdf`, scope pages 1-204.
- Screenshots of 1.0.1: `e2e/shots-v1.0.1/`.

## Known weak spots in how this was built
The enlarged topology exhibit was broken in 1.0.0 while the tests passed, because the screenshot was never opened. Look at screens after interface changes.
