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
5. DONE on branch `claude/project-thread-2asao4` (PR, not merged): lab engine timers, STP states over time, RIP and EIGRP computation.
6. Interface: smoother, Apple liquid-glass style; topology text size, password recovery, Safari, 240-minute sitting, time estimates.
7. Features that compete with paid products: built on branch `claude/project-thread-fgatye` (PR open, not merged). Study plan (spaced review, streak, daily goal, heatmap) and Progress report (PDF via print, CSV). Not built: a new database table (everything is derived from attempts, so backup/restore covers it), a server-side PDF library (browser print is enough and adds no dependency), reminders/notifications (a local app has no way to reach zain when it is closed), and spaced review ahead of schedule.
   Notes: review sessions are stored as kind `retest` titled "Spaced review", so they never count as independent evidence. The daily goal is kept in browser localStorage.
5. Lab engine: timers, STP states over time, RIP and EIGRP computation.
6. Interface: smoother, Apple liquid-glass style (motion done on branch `claude/project-thread-2cxoyg`, waiting for merge); topology text size, password recovery, Safari, 240-minute sitting, time estimates.
7. Features that compete with paid products (2-3).

## In progress
Item 2. Done (cloud branch `claude/project-thread-7xudez`, PR on GitHub, not merged yet):
(a) `seed.py` loads `extra.json` as pool `extra`; (c) `backend/zainsim/exam/generator.py`: every trial attempt is reordered per attempt (practical tasks spread out, few same-domain neighbours); on a repeat, seen single-choice and practical tasks are swapped for unseen ones of the same skill (retest and extra pools); new **Mixed exam** (`POST /api/mixed`, card on Assessments) builds 120 tasks from the whole bank with the trial blueprint, unseen first, at most 1 task per `verification.family`. Mixed exams are not independent trial evidence.
Still open: (b) more knowledge items (multi, dnd, dropdown, exhibit have no substitutes, so on a trial repeat those 50 stay the same tasks in a new order); (d) let retests use the practical extra tasks.
pytest 65 passed, Vitest 11 passed on the branch (2026-11-30). Playwright not rerun. One screenshot of the Assessments page checked.
New extra tasks need human review like the rest of the bank.
GitHub repo sw0o/ZainSimV2 now holds the code (zain pushed main on 2026-11-30); parallel cloud threads work on branches there.

## Study report (branch claude/project-thread-zbhhqv, cloud thread)
Done: printable study report per finished attempt at `/api/attempts/{id}/report.html` (JSON at `report.json`), code in `backend/zainsim/report/`. Results page has "Study report" and "PDF" buttons; PDF = browser print dialog, no new dependency. Tests: `backend/tests/test_report.py` (6). Screenshots: `e2e/shots-report/`.
Next if wanted: a cross-attempt progress report.

## Certification simulation (branch claude/project-thread-cz8q7i)
Third start option "Certification sim" beside Exam Mode and Try Mode (desktop only). Stored as mode `exam` + nav_policy `cert`: one non-pausable clock, no exit button, Mark for review, review screen after the last item (review all / incomplete / marked, End review ends the exam), score report 300-1000 with practice pass mark 825 (not an official Cisco figure) and three blueprint sections. Code: `frontend/src/lib/cert.ts`, `components/ScoreReport.tsx`, `pages/Workspace.tsx`. Waiting on PR review.

Accessibility pass (cloud thread): done on branch `claude/project-thread-rgl4i4`, PR open, waiting for zain to merge. Next: try it once with VoiceOver on the Mac. Notes in `docs/ACCESSIBILITY.md`.

## Cloud branches waiting for review
- `claude/project-thread-xdhkn9`: first-run guided tour (8 steps, spotlight on the sidebar, once per account, replay in Settings). Files: `frontend/src/components/tour/`, small hooks in `Layout.tsx` and `Settings.tsx`; the e2e `register()` helper now skips the tour. Vitest 17 and Playwright 6 passed in the cloud container.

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
- Backup/restore and offline app shell are on branch `claude/project-thread-8ug7yv` (PR), not yet on main. Restore replaces every account and keeps a copy in `data/backups/`.
- Content: 360 trial tasks (46 checked by oracle, 123 by the simulator, 191 author-reviewed), 246 retest items.
- The acceptance criterion "three independently validated trials" is not met.
- CI: `.github/workflows/ci.yml` checks every pull request (see `TESTING.md`). pytest 2521 passed, Playwright 5 passed on 2026-12-01 in a cloud container.
- Last test runs: pytest 60 passed (1.0.0, backend unchanged since); Vitest 11 and Playwright 5 passed (1.0.1).
- Reference PDF: `~/Desktop/CCNA 200-301 Notes - Jeremys IT Lab.pdf`, scope pages 1-204.
- Screenshots of 1.0.1: `e2e/shots-v1.0.1/`.

## Known weak spots in how this was built
The enlarged topology exhibit was broken in 1.0.0 while the tests passed, because the screenshot was never opened. Look at screens after interface changes.
