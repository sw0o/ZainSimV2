# Updates (newest first)

## 2026-11-30 (cloud thread, branch `claude/project-thread-2asao4`)
- Queue item 5 (lab engine) done on a branch, PR open: simulated clock; STP listening/learning/max age (50 s indirect, 30 s direct, PortFast and Rapid PVST+ immediate), `spanning-tree vlan X forward-time/max-age/hello-time`; OSPF adjacency states while forming and dead timer; RIP (v1/v2, hop count, split horizon, auto-summary, passive, default origination, invalid timer) and EIGRP (composite metric, FD/RD, successors, feasible successors, variance, hold timer, goodbye) computed; new shows `show ip eigrp neighbors/topology/interfaces`, `show ip rip database`, `show ip route rip/eigrp`. Grading uses the settled state. pytest 78 passed; content build 0 errors, bank unchanged. Interface not looked at.
## 2026-11-30 (cloud thread, branch claude/project-thread-7xudez)
- Exam generation: trial attempts are reordered every time and repeats swap seen single-choice and practical tasks for unseen ones of the same skill; new 120-task Mixed exam from the whole bank, unseen first. Extra practical pool now loaded. pytest 65 passed.
## 2026-11-30 (cloud thread)
- Added the Certification simulation mode zain asked for (Pearson VUE style practice sitting). pytest 61, Vitest 14, Playwright 6 passed; review screen and score report screenshots checked by eye (`e2e/screenshots/50-53`).

## 2026-12-01
- CI added (branch `claude/project-thread-y2mibp`): GitHub Actions runs lint, bank rebuild, pytest on Python 3.11 and 3.13, Vitest, typecheck, build and Playwright on every pull request. New tests found and fixed two bugs: `vlan 1002` / `no vlan 1` crashed the simulator, and `labs/checks.py` did not parse on Python 3.11. pytest now 2521 passed.
- Cloud branch `claude/project-thread-8ug7yv`: restore from backup (Settings and `manage restore`, safety copy first) and installable app with offline interface shell (service worker caches files only, never API data). pytest 63 passed, Vitest 11 passed, checked in Chromium: download, bad file refused, restore, sign-in again, offline reload shows the "server not running" message. Playwright journey 5 passed (one earlier run had 1 flaky timeout in the drag-label step, passed on rerun). Not checked in Safari.
- Added an exportable study report (score, benchmark, category/type/domain/skill breakdown, study plan, every missed question with answer, explanation and pages). Opens from the results page; saves as PDF from the print dialog. pytest 66 passed, Vitest 11 passed, checked on screen with Playwright. Playwright e2e suite not rerun.
- Queue item 7 (features that compete with paid products), built in a cloud thread on branch `claude/project-thread-fgatye`, PR to `main`: Study plan page (spaced review of missed questions in Leitner boxes, daily goal, streak, activity heatmap, 7-day forecast) and a Progress report page (print or save as PDF, CSV exports of attempts, skills and the review deck). New code is in `backend/zainsim/study/`, `frontend/src/pages/Study.tsx`, `Report.tsx`, `frontend/src/lib/study.ts`. pytest 65 passed, Vitest 14 passed; Study and Report screens checked in screenshots (desktop, phone width, print).
- Queue item 6 (part): Liquid Glass style motion added in the frontend on branch `claude/project-thread-2cxoyg` (cloud thread, PR on GitHub). Springs, glass surfaces, sliding indicators, page and dialog transitions. Vitest 11 and Playwright 5 passed; screens looked at in dark, light and phone width. Other parts of item 6 (topology text size, Safari check, time estimates) not done.
- Added 97 generated practical tasks (extra pool), each run in the simulator at build time. Not loaded by the app yet. Work paused; push to GitHub waits for zain because the repo is public.
- Reviewed the 191 conceptual questions against the notes text: no wrong key found, 11 items reworded, 7 page references corrected, doubtful ones listed in `docs/QUESTION_REVIEW.md`. Not independent human validation.
- zain approved the improvement push and asked for exams of at least 120 mixed tasks that never look alike, and a smoother interface.
- zain asked for files that let the chat be cleared without losing anything. Added `CLAUDE.md`, `STATUS.md` and `UPDATES.md`.
- zain asked what can be improved. Reviewed the bank and gave seven items (in `STATUS.md`). No choice yet.

## 2026-11-30
- zain asked for screenshots: 20 captured. Found and fixed broken topology enlargement and panel fitting (1.0.1), added a browser check.
- zain asked to stop the local server: stopped, data kept.
- Version 1.0.0 built from zero following zain's spec; tests, scripts and documents finished. Details: `CHANGELOG.md`, `docs/DEVELOPMENT_JOURNAL.md`.
