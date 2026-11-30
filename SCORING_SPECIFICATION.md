# Scoring specification, version 1.0.0

Code: `backend/zainsim/grading/`. Any change to a formula requires a new `SCORING_VERSION`; stored scores keep their version.

## Item score s (0..1)
| Type | Score |
| --- | --- |
| Single, single-select exhibit | 1 if correct, otherwise 0 |
| Multiple | max(0, (correct selected - incorrect selected) / number correct) |
| Drag and drop | fraction placed correctly; ordering: fraction in the exact position |
| Dropdown | fraction of blanks correct |
| Configuration | weighted goal checks passed x fraction of "must keep working" checks passed |
| Troubleshooting | 0.35 root cause + 0.45 repair + 0.20 verification |
| Full lab | 0.60 functionality + 0.20 configuration + 0.10 verification + 0.10 documentation |

Verification counts only commands entered after the last real configuration change, and only if some repair or functionality was achieved. Documentation also needs some functionality. The free-text troubleshooting explanation is stored and not graded. "Correct" means s >= 0.9995.

## Category and attempt score
Difficulty multiplier m: easy 1.00, medium 1.25, hard 1.50. Category score C = sum(m s) / sum(m).

Technical = 0.45 Knowledge + 0.15 Configuration + 0.20 Troubleshooting + 0.20 Labs. Practical = the last three divided by 0.55. Difficulty is applied once (inside categories) and category weight once (across them). Absent categories (retests) are left out and weights rescaled. Unanswered items score 0.

## Time
Efficiency = expected seconds / active seconds over answered items. It never changes a score.

## Reproducibility
Graders are pure functions of (type, key version, answer, stored evidence).
