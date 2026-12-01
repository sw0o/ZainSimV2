# Accessibility

Target: WCAG 2.2 level AA, usable with a keyboard alone and with a screen reader (VoiceOver on macOS).
Checked by `e2e/a11y.spec.ts` (axe on every screen in both themes, plus a keyboard-only walkthrough).
Not yet checked by a person using VoiceOver; the announcements below were verified in the DOM, not heard.

## Keyboard
| Where | Keys |
| --- | --- |
| Any page | First Tab shows "Skip to content". After moving to another page, focus is on its heading. |
| Exam workspace | Alt+N next, Alt+P previous, Alt+F flag, Alt+U not sure. Opening a question puts focus on its text, so Tab goes to the answers. |
| Single / multiple answer | Tab into the options. Arrow keys move between single-answer options; Space selects. |
| Confidence, filters, sign-in mode | One Tab stop; arrow keys, Home and End choose. |
| Drag and drop (match, classify) | Tab to an item, Enter selects it, Tab to a target's "Place here", Enter places it. Focus stays on the placed item. Escape cancels. "Move back here" returns a placed item. |
| Drag and drop (ordering) | "Move up" and "Move down" buttons per step; focus stays in the row. The grip handle also works with Space and arrows. |
| Port labels on a topology | Enter on a role, then Tab to a port and Enter. The role stays selected for further ports; Escape ends. |
| Lab | Device tabs: arrow keys switch devices. Tab enters the console. In the console Tab completes commands and ? lists them; **Esc leaves the console** back to the device tabs. On the topology, Enter on a device opens its console. |
| Dialogs | Focus is kept inside; Esc closes and focus returns to the button that opened it. |

## Screen reader
- One polite and one assertive live region at the app root (`src/lib/a11y.tsx`, `useAnnounce`).
- Announced: question number and type on every question change; Check results with the explanation; hints; flag and not-sure changes; each drag-and-drop placement with what is left; ordering moves; link up/down count in labs; save failure and recovery; 30, 10, 5 and 1 minutes left; time up.
- Topologies carry a hidden text list of devices, addresses and links (with up/down state in labs). Only what the drawing shows is listed.
- Charts carry hidden data tables. Correct and incorrect marks in feedback are read as words, not colour.
- Each page sets the window title.

## Visual
- Focus ring on every control, including on blue fills and inside the console.
- Light-theme ok, warn and err colours and the control border colour (`--line2`, both themes) were raised to meet 4.5:1 for text and 3:1 for control borders.
- Reduced motion turns off CSS animation and the animated sign-in graphic. Forced-colours mode keeps focus and selection visible.

## Known limits
- The console relies on xterm's screen-reader mode; long command output is read as it arrives and can be verbose.
- The "Active time per question" chart is mouse-only; the Questions table below it has the same data with review links.
