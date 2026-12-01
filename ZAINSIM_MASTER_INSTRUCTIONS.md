# ZainSim master instructions

The permanent source of truth. Keep it accurate: when code and this file disagree, fix one of them in the same change.

## 1. Product

ZainSim is a local-first CCNA examination and network engineering assessment environment for macOS (Apple Silicon), served at `http://localhost:3000`, in English. Its purpose is to measure whether the learner understands, applies, configures and troubleshoots networking, and to name specific knowledge gaps with evidence, not to show a percentage alone.

ZainSim was built from zero. It must not copy, import, migrate or depend on the earlier "CCNA Assessment Lab".

### Scope
Assessment 1: *Jeremy's IT Lab CCNA 200-301 Notes* (2024), pages 1-204, ending before IPv6. Topics: devices, interfaces and cabling, OSI/TCP-IP, IOS fundamentals, Ethernet switching, MAC tables, ARP, IPv4 addressing, IPv4 header, routing fundamentals, static and default routing, longest prefix match, subnetting (FLSM, VLSM, CIDR), VLANs, trunking, native VLAN, inter-VLAN routing, STP, RSTP, EtherChannel, dynamic routing principles, RIP/EIGRP concepts, single-area OSPF, FHRP, TCP/UDP.

### Exclusions
IPv6 and everything after page 204 (ACL, NAT, DHCP, CDP and so on). The content build fails if such a term appears. No cloud services, paid infrastructure, Cisco software, invented percentiles or external benchmark data.

## 2. Requirements

| Area | Requirement |
| --- | --- |
| Trials | 3 trials, 120 tasks each, 240 minutes each, 360 unique tasks, same blueprint |
| Types per trial | 52 single, 15 multiple, 12 drag and drop, 9 dropdown, 14 exhibit, 8 configuration, 7 troubleshooting, 3 full labs |
| Difficulty per trial | 18 easy, 30 medium, 72 hard. Hard means reasoning, never ambiguity |
| Mapping | Every question maps to skills and Jeremy pages, and is marked official objective or supplemental |
| Try Mode | Pause/resume, autosave, free navigation, flag, Not Sure, hints, checking, full history, active time separate from elapsed time. Assisted attempts are labelled and excluded from independent benchmarks |
| Exam Mode | Fixed deadline, server clock, no hints or feedback, automatic submission, free or forward-only navigation fixed at the start |
| Review Mode | Answers, explanations, timeline replay, lab evidence, weaknesses, page references, targeted retests. History is immutable |
| Labs | Evidence from operational state, partial credit, isolated reproducible state. Simulation must be labelled as simulation |
| Claims | Never claim unverified questions, authentic emulation or passed tests that were not run |

## 3. Architecture and technology

Modular monolith. One FastAPI process serves the JSON API and the built React interface on port 3000. See `ARCHITECTURE.md`.

| Choice | Reason |
| --- | --- |
| Python 3.13, FastAPI, Pydantic, SQLAlchemy 2, Alembic | Requested stack, typed, maintained |
| SQLite in WAL mode | Local-first. No SQLite-specific SQL except the backup endpoint, so `ZAINSIM_DB` can point to PostgreSQL later (not tested) |
| One process for API and interface | One origin, no proxy, less memory on an 8 GB Mac. Spec's "backend and frontend services" are both health-checked by the start script |
| Argon2id, server-side sessions | Current password-hashing practice; revocable sessions |
| React 19, TypeScript 7, Vite 8, Tailwind 4 | Requested stack |
| React Flow, xterm.js, Recharts, dnd-kit | Topologies, consoles, charts, accessible drag and drop |
| Own network simulator | No licensed images exist on this Mac (section 9) |

## 4. Folder structure
```
backend/zainsim/        application package
  netsim/               network simulator (model, engine, cli, show)
  labs/                 Lab Engine abstraction, providers, state checks
  exam/                 attempt lifecycle, autosave, events, labs, finalisation
  grading/              graders and scoring engine
  analytics/            diagnostics, segments, benchmarks
  content/              taxonomy and bank loader
  auth/                 accounts and sessions
backend/migrations/     Alembic
backend/tests/          pytest
content/authoring/      question sources and build.py (the validator)
content/bank/           generated bank + validation.json (do not edit)
frontend/src/           interface
e2e/                    Playwright journey and screenshots
data/                   the learner's database and backups (never in git)
docs/DEVELOPMENT_JOURNAL.md
```

## 5. Database
`users, auth_sessions, assessments, trials, skills, questions, question_versions, question_skills, trial_questions, attempts, attempt_sessions, attempt_questions, answers, answer_revisions, interaction_events, confidence_records, question_scores, attempt_scores, benchmark_results, skill_diagnostics, lab_definitions, lab_instances, lab_events, retests`. Definitions: `backend/zainsim/models.py`. Questions are versioned by content hash; attempts reference versions, and scores carry a scoring version, so history never changes when content or scoring changes.

## 6. API
Interactive reference at `/api/docs`. Mutations need the header `X-ZainSim: 1`.

| Group | Endpoints |
| --- | --- |
| System | `GET /api/health`, `/system/status`, `/system/backup`, `/system/backups`; `POST /system/restore/check`, `/system/restore` (raw `.db` body, header `X-ZainSim-Confirm: restore`) |
| Auth | `POST /auth/register, /auth/login, /auth/logout`, `GET /auth/me` |
| Assessments | `GET /assessments`, `POST /attempts`, `POST /retests` |
| Attempt | `GET /attempts/{id}`, `/clock`; `POST /pause, /resume, /submit, /events` |
| Question | `POST /attempts/{id}/q/{pos}/open, /state, /hint, /check`; `PUT .../answer` |
| Lab | `POST .../lab, /lab/exec, /lab/assist, /lab/reset`; sandbox equivalents under `/sandbox` |
| Results | `GET /attempts/{id}/results, /review/{pos}, /export.json, /export.csv` |
| Analytics | `GET /dashboard, /analytics/skills, /analytics/benchmarks, /labs/capabilities` |

## 7. Design system
Tokens are CSS variables in `frontend/src/index.css` (dark and light). Dark: background #0B1120, surface #111C30, primary #2563EB, text #F8FAFC, muted #94A3B8. Chart series: blue, amber, teal (dark #3B82F6 #D97706 #0D9488; light #2563EB #C2410C #0D9488), checked for colour-blind separation and contrast. Error text in dark uses #F87171 because #EF4444 is too dark for small text on navy. Type: Inter and JetBrains Mono, bundled. Components: `components/ui.tsx`. Rules: one accent, colour never alone, visible focus, reduced motion respected, no lab panel for ordinary questions.

## 8. Assessment rules, timing and events
- Exam: `deadline_at = start + 240 min`, enforced on every request and by a 5-second sweep. Late answers are refused. Results are stamped with the deadline.
- Try: only open sessions count. The countdown goes past zero and never submits by itself.
- Events are sequenced per attempt by the server: opened, revisited, first_answer, answer_changed, answer_cleared, flagged, unflagged, marked_not_sure, confidence_submitted, hint_accessed, lab_opened, cli_command, lab_checked, lab_reset, answer_submitted, timeout, first_interaction, focus, blur, heartbeat, paused, resumed. Client ids make retries harmless.
- Every discrete change is saved in order; text typing is debounced by 500 ms. A change made offline is stamped when it reaches the server.
- Active time: counted while the window is visible with input in the last 90 s; the server caps it at real session time.
- ZainSim never claims to know when a learner recognised an error.

## 9. Scoring, diagnostics, benchmarks, labs
- Scoring: `SCORING_SPECIFICATION.md`.
- Skill taxonomy: `backend/zainsim/content/taxonomy.py` (14 domains, 60 skills, misconception tags).
- Diagnostics: evidence is the first exposure of a question, answered, without hint or check. Thresholds are constants in `analytics/engine.py`: 3 observations minimum, mastered 85%, gap 60%, solid 70%, slow 1.75x. Each label stores its reason. "Observed" and "inferred" are separate.
- Segments: four equal blocks compared with what the learner's own results on the same category and difficulty in the other blocks predict. Causes are never asserted.
- Benchmarks: absolute (85/80/75/75/95), personal, cross-trial (two different independent trials including the latest). Internal standards, not Cisco's.
- Labs: `zainsim` provider only. GNS3 and CML are detected and reported, not implemented.

## 10. Question requirements
`QUESTION_AUTHORING_GUIDE.md`. Verification methods: `oracle` (key recomputed by code), `simulator` (exhibit or task run in the simulator), `author-reviewed` (written and reviewed by its author only; no second expert).

## 11. Security and reliability
Bound to 127.0.0.1; trusted hosts only; HttpOnly SameSite=Strict cookie; custom header against CSRF; CSP; lockout after 8 failures; keys stay on the server until submission (tested on all 360 tasks); per-user access checks; installer backs up the database and never deletes `data/`.

## 12. Testing
`TESTING.md`. A release needs a clean content build, pytest, vitest, type check and Playwright.

## 13. Limitations
See `PROJECT_STATUS.md`.

## 14. Future work
Second-person review of author-reviewed items. A GNS3 provider if licensed images become available. Larger retest pool with practical tasks. PostgreSQL test run.
