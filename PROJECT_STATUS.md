# Project status (2026-12-01, version 1.0.1)

Current state and open decisions: `STATUS.md`. This file holds counts, test results and limitations.

**Phase:** stages 1-6 done for version 1.0.0. The server on port 3000 was started, stopped and restarted with the .command files.

## Completed
Foundation, exam engine (8 task types, Try, Exam, Review), events and timing, scoring 1.0.0, diagnostics, benchmarks, charts, Lab Engine with simulator and sandbox, retests, export and backup, dark and light themes, macOS scripts, documentation.

## Questions
| | Count |
| --- | --- |
| Trial tasks | 360 (3 x 120) |
| Key recomputed by code (oracle) | 46 |
| Generated or executed in the simulator | 123 (includes 24 configuration, 21 troubleshooting, 9 full labs) |
| Conceptual, reviewed by their author only | 191 |
| Retest items (separate, knowledge only) | 246 |

All 360 pass the automated build rules. No second network expert has reviewed the 191 conceptual items, so they are not independently verified.

## Network emulation
ZainSim simulator only: a limited simulation, no Cisco software. GNS3: not installed, adapter is detection only. CML: not available (x86-64 host and licence). Timers run on a simulated clock (STP listening/learning/max age, OSPF adjacency states and dead timer, EIGRP hold, RIP invalid); RIP and EIGRP routes are computed. Limits: no RIP holddown, no EIGRP query/active state, no broadcast storms, no multi-area route types.

## Tests last run
| Suite | Result |
| --- | --- |
| Content build | 0 errors, 22 warnings (similar wording among retest items) |
| pytest | 60 passed (run on 1.0.0; backend unchanged since) |
| Vitest | 11 passed |
| TypeScript | no errors |
| Playwright (Chromium) | 5 passed on 1.0.1, no console errors |
| Scripts | install twice, start, second start, check, stop, foreign process untouched, port conflict: as expected |

**Failed tests:** none. **Known blockers:** licensed images for authentic emulation.

## Remaining and limitations
- Independent review of the 191 conceptual items.
- Retest sessions have no practical tasks beyond ones already seen.
- The free-text fault explanation is stored, not graded.
- Not tested: a real 240-minute sitting, Safari, Firefox, PostgreSQL, a screen reader used by a person.
- Password recovery does not exist.
- The exam interface works on a phone, but labs are meant for a desktop.

## Next
1. Review flagged conceptual items as the learner reports doubts. 2. Practical retest pool. 3. GNS3 provider if licensed images appear.
