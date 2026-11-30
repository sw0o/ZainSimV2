# Updates (newest first)

## 2026-11-30 (cloud branch `claude/project-thread-xdhkn9`)
- Added a first-run guided tour: 8 short steps (welcome, dashboard, assessments, inside an attempt, skills, results and benchmarks, lab engine, settings) with a spotlight on each sidebar item. Opens once per account (flag kept in this browser's localStorage), skippable with Escape, keyboard friendly, replay from Settings. New tests: `tour.test.tsx` (6) and `e2e/tour.spec.ts`; `journey.spec.ts` now closes the tour after sign-up. Checked on screen at 1440x900 dark and light and at 390x844.

## 2026-12-01
- Added 97 generated practical tasks (extra pool), each run in the simulator at build time. Not loaded by the app yet. Work paused; push to GitHub waits for zain because the repo is public.
- Reviewed the 191 conceptual questions against the notes text: no wrong key found, 11 items reworded, 7 page references corrected, doubtful ones listed in `docs/QUESTION_REVIEW.md`. Not independent human validation.
- zain approved the improvement push and asked for exams of at least 120 mixed tasks that never look alike, and a smoother interface.
- zain asked for files that let the chat be cleared without losing anything. Added `CLAUDE.md`, `STATUS.md` and `UPDATES.md`.
- zain asked what can be improved. Reviewed the bank and gave seven items (in `STATUS.md`). No choice yet.

## 2026-11-30
- zain asked for screenshots: 20 captured. Found and fixed broken topology enlargement and panel fitting (1.0.1), added a browser check.
- zain asked to stop the local server: stopped, data kept.
- Version 1.0.0 built from zero following zain's spec; tests, scripts and documents finished. Details: `CHANGELOG.md`, `docs/DEVELOPMENT_JOURNAL.md`.
