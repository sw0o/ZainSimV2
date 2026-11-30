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
7. Features that compete with paid products: built on branch `claude/project-thread-fgatye` (PR open, not merged). Study plan (spaced review, streak, daily goal, heatmap) and Progress report (PDF via print, CSV). Not built: a new database table (everything is derived from attempts, so backup/restore covers it), a server-side PDF library (browser print is enough and adds no dependency), reminders/notifications (a local app has no way to reach zain when it is closed), and spaced review ahead of schedule.
   Notes: review sessions are stored as kind `retest` titled "Spaced review", so they never count as independent evidence. The daily goal is kept in browser localStorage.

## In progress
Item 2, paused at commit 2dc013e. Done: `content/authoring/extra_lab.py` builds 97 practical tasks (52 config, 36 troubleshoot, 9 labs) into `content/bank/extra.json`; build 0 errors.
Next: (a) `seed.py` does not load `extra.json` yet, so the app does not show these tasks; (b) write knowledge items for the extra pool; (c) exam generator: at least 120 tasks, unseen first, few per `verification.family`; (d) let retests use the practical extra tasks. pytest not rerun after the change to the `saved` check in `labs/checks.py`.
New extra tasks need human review like the rest of the bank.
zain said local work uses plan usage, not the cloud credit. GitHub repo sw0o/ZainSimV2 exists and is PUBLIC; nothing pushed, waiting for zain's answer.

## Facts to keep
- Content: 360 trial tasks (46 checked by oracle, 123 by the simulator, 191 author-reviewed), 246 retest items.
- The acceptance criterion "three independently validated trials" is not met.
- Last test runs: pytest 60 passed (1.0.0, backend unchanged since); Vitest 11 and Playwright 5 passed (1.0.1).
- Reference PDF: `~/Desktop/CCNA 200-301 Notes - Jeremys IT Lab.pdf`, scope pages 1-204.
- Screenshots of 1.0.1: `e2e/shots-v1.0.1/`.

## Known weak spots in how this was built
The enlarged topology exhibit was broken in 1.0.0 while the tests passed, because the screenshot was never opened. Look at screens after interface changes.
