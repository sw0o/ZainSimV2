# Review of the 191 conceptual questions (2026-12-01)

Method: every conceptual trial item (80 hard, the rest easy and medium) was read with its key, distractors and explanation, and compared with the text of Jeremy's notes, pages 1-204. The notes contain diagrams that have no text (for example most of pages 51-58 and 60-65); items citing those were judged from general Cisco knowledge.

**This is not independent validation.** It was an AI review. No second human network expert has checked the bank.

## Result
No key was found to be wrong. Changed items:

| Item | Change |
| --- | --- |
| T1-SI046 | A distractor about group numbers could be read as true for a single port; made specific |
| T1-DN004 | "After a topology change" did not imply Max Age; stem now says the port stops receiving BPDUs |
| T2-SI007 | Awkward stem rewritten |
| T2-SI022 | "All switches" was too broad; transparent switches do not synchronise |
| T2-SI025 | Explanation referred to option positions, but options are shuffled |
| T2-DN011 | Remote group number wording made unambiguous |
| T3-DN011 | Stated that the bundle is a trunk |
| T3-SI013 | Explanation attributed the cost difference to the wrong cause |
| T3-SI022 | Distractor with `shutdown` was also true, since a shut port sends no DTP |
| T3-MU007 | Default priorities stated |
| T3-MU014 | Next hop reachability stated |
| T1-SI005, T1-SI008, T2-SI026, T3-SI005, T3-SI009, T3-SI018, T3-SI044 | Page references corrected |

## Doubtful: needs a person with real equipment
| Item | Doubt |
| --- | --- |
| T2-SI046 | Flag I after a missing LACP partner depends on platform; some Catalyst models suspend the port (s) |
| T1-SI040, T3-MU009 | Notes say down/down for a missing VLAN. With an existing VLAN and no active port, some switches show up/down |
| T2-MU009 | Notes say SVIs are shut down by default. On many IOS versions a new SVI other than VLAN 1 is not |
| T2-SI051 | HSRP address tie-break is Cisco behaviour but is not in the text of the cited pages |
| T3-SI027 | Speed mismatch result is correct on Cisco copper ports, but is not stated in the cited pages |
| T3-SI013 | 1000BASE-LX on multimode normally needs a mode-conditioning patch cord; the notes simplify this |
