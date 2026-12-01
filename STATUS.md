# Status (updated 2026-12-01)

**Version:** 1.0.1. **Code:** GitHub `sw0o/ZainSimV2`; zain's Mac copy is `~/Desktop/ZainSim`.
**Run:** `Start-ZainSim.command` / `Stop-ZainSim.command`, http://localhost:3000, or the desktop app (see below).

## Where we stopped
All 11 cloud pull requests (#1-#11) were combined on branch `claude/project-thread-5t7287` and tested together; one pull request takes that branch into `main`. Details of each merge: `UPDATES.md` (2026-12-01, consolidation).
Final build is in `main` and on the Mac. A visual check on the Mac found 3 bugs (lab answered count, console under the footer on short windows, prompt lost after reload); fixed on a follow-up pull request (UPDATES.md, "fixes after the visual check").
Next: merge that pull request, pull `main` on the Mac, restart the app.

## What is in the combined build
- Exams: every exam has at least 120 tasks and is ordered per attempt; repeats swap seen single-choice and practical tasks for unseen ones; Mixed exam from the whole bank (703 tasks); the 97 extra practical tasks are loaded (pool `extra`).
- Certification sim: one clock, mark for review, review screen, 300-1000 score report (825 is a practice mark, not Cisco's).
- Lab engine: simulated clock, STP listening/learning/max age, OSPF adjacency states and dead timer, RIP and EIGRP route computation. Verification commands typed before the network has converged do not earn verification credit (as on real gear: wait, then verify).
- Study plan (spaced review, streak, daily goal, heatmap), progress report (print/PDF, CSV), per-attempt study report (HTML/PDF).
- Backup and restore in Settings and `manage backup|restore`; installable app shell (opens when the server is stopped and says so).
- Liquid Glass motion, accessibility pass (keyboard, screen reader, contrast), first-run guided tour (9 steps, incl. Study plan).
- Desktop app (`desktop/`): macOS .dmg and Windows installer via PyInstaller + pywebview; GitHub workflow "Desktop installers" builds both.
- CI (`.github/workflows/ci.yml`): ruff, bank build, pytest on Python 3.11 and 3.13, Vitest, typecheck, build, Playwright.

## Last test run (2026-12-01, cloud container, combined branch)
ruff clean; content build 0 errors (22 warnings); pytest 2589 passed (also on Python 3.11); Vitest 25 passed; typecheck and build clean; Playwright 9 passed (journey 6, a11y 2 incl. axe 0 violations on all screens incl. study, report and tour, tour 1). Desktop app built with PyInstaller on Linux and its `--smoke` start passed. Screens looked at: assessments, lab, cert item, study plan, settings.
The Vitest keyboard drag-and-drop test that failed on GitHub CI was a real focus bug (fixed); 0 failures in 15 runs under load afterwards.

## Queue (from zain's improvement list)
1. DONE: review of the 191 conceptual questions (`docs/QUESTION_REVIEW.md`). AI review only.
2. Mostly done: 120+ task exams that differ each time. Still open: substitutes for multi, dnd, dropdown and exhibit tasks (need more knowledge items); retests using the practical extra tasks.
3. Practical retest tasks: not started.
4. Why-wrong explanations for the remaining options: not started.
5. DONE: lab engine timers, STP states, RIP and EIGRP. Not modelled: RIP holddown, EIGRP query/active state, Null0 summary routes.
6. Part done: motion and glass. Open: topology text size, password recovery, Safari check, real 240-minute sitting, time estimates.
7. DONE: study plan, progress report, study report, certification sim.

## Desktop app
- Build on the Mac: `bash desktop/build-mac.sh` gives `dist/ZainSim-<version>-arm64.dmg`. Windows: `desktop\build-windows.ps1`. Or GitHub Actions "Desktop installers".
- Data: `~/Library/Application Support/ZainSim` (macOS), `%APPDATA%\ZainSim` (Windows). First start copies `~/Desktop/ZainSim/data/zainsim.db` (copy, not move). Not code-signed: first open needs Control-click > Open.
- No Arabic interface (zain, 2026-11-30).

## Facts to keep
- Content: 360 trial tasks (46 oracle, 123 simulator, 191 author-reviewed), 246 retest items, 97 extra practical tasks. Extra tasks still need human review.
- The acceptance criterion "three independently validated trials" is not met.
- Browser tests run the server with `ZAINSIM_SIM_SPEED=120` so scripted typing sees labs converge; the app uses 1 (real time).
- `PW_CHROMIUM=/path/to/chromium` lets Playwright use a preinstalled browser.
- Not checked: Safari, VoiceOver by a person, the native desktop window on a real Mac/PC screen.
- Reference PDF: `~/Desktop/CCNA 200-301 Notes - Jeremys IT Lab.pdf`, scope pages 1-204.

## Known weak spots in how this was built
The enlarged topology exhibit was broken in 1.0.0 while the tests passed, because the screenshot was never opened. Look at screens after interface changes.
