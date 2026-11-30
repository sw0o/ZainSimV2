# Updates (newest first)

## 2026-12-01
- Queue item 7 (features that compete with paid products), built in a cloud thread on branch `claude/project-thread-fgatye`, PR to `main`: Study plan page (spaced review of missed questions in Leitner boxes, daily goal, streak, activity heatmap, 7-day forecast) and a Progress report page (print or save as PDF, CSV exports of attempts, skills and the review deck). New code is in `backend/zainsim/study/`, `frontend/src/pages/Study.tsx`, `Report.tsx`, `frontend/src/lib/study.ts`. pytest 65 passed, Vitest 14 passed; Study and Report screens checked in screenshots (desktop, phone width, print).
- Added 97 generated practical tasks (extra pool), each run in the simulator at build time. Not loaded by the app yet. Work paused; push to GitHub waits for zain because the repo is public.
- Reviewed the 191 conceptual questions against the notes text: no wrong key found, 11 items reworded, 7 page references corrected, doubtful ones listed in `docs/QUESTION_REVIEW.md`. Not independent human validation.
- zain approved the improvement push and asked for exams of at least 120 mixed tasks that never look alike, and a smoother interface.
- zain asked for files that let the chat be cleared without losing anything. Added `CLAUDE.md`, `STATUS.md` and `UPDATES.md`.
- zain asked what can be improved. Reviewed the bank and gave seven items (in `STATUS.md`). No choice yet.

## 2026-11-30
- zain asked for screenshots: 20 captured. Found and fixed broken topology enlargement and panel fitting (1.0.1), added a browser check.
- zain asked to stop the local server: stopped, data kept.
- Version 1.0.0 built from zero following zain's spec; tests, scripts and documents finished. Details: `CHANGELOG.md`, `docs/DEVELOPMENT_JOURNAL.md`.
