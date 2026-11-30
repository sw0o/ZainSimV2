# Status (updated 2026-12-01)

**Version:** 1.0.1. **Location:** `~/Desktop/ZainSim`, local git repository, no remote.
**Run:** `Start-ZainSim.command` / `Stop-ZainSim.command`, http://localhost:3000. zain asked to stop it on 2026-11-30; start it only when needed or asked.

## Where we stopped
The app is complete for version 1.0.x. zain asked for areas to improve and received the list below. **zain has not picked one. Do not start any of them yet.**

## Waiting for zain: improvement list (recommended: 1, then 3)
1. Review the 191 conceptual questions (80 hard) that only their author reviewed. Plan: compare each with Jeremy's pages and list doubtful ones. Still not independent; a second expert is stronger.
2. More evidence per skill: 27-35 of 60 skills have fewer than 3 items in each trial, so about half show "Insufficient Evidence" after one trial.
3. Practical retest tasks: all 246 retest items are single-answer.
4. Error diagnosis: 231 of 594 wrong options of single-select items (39%) have a misconception tag.
5. Labs are a simulation: no timers or transitional STP states, RIP/EIGRP not computed. Real IOS needs images zain is licensed to use.
6. Expected times are fixed by type and difficulty, so the speed label is approximate until calibrated.
7. Small: text size in tall lab topologies, no password recovery, Safari and a real 240-minute sitting not tested.

## In progress
Nothing.

## Facts to keep
- Content: 360 trial tasks (46 checked by oracle, 123 by the simulator, 191 author-reviewed), 246 retest items.
- The acceptance criterion "three independently validated trials" is not met.
- Last test runs: pytest 60 passed (1.0.0, backend unchanged since); Vitest 11 and Playwright 5 passed (1.0.1).
- Reference PDF: `~/Desktop/CCNA 200-301 Notes - Jeremys IT Lab.pdf`, scope pages 1-204.
- Screenshots of 1.0.1: `e2e/shots-v1.0.1/`.

## Known weak spots in how this was built
The enlarged topology exhibit was broken in 1.0.0 while the tests passed, because the screenshot was never opened. Look at screens after interface changes.
