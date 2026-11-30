# Development journal

## 2026-11-30
**Environment.** macOS 27.0.1, Apple M1, 8 GB, Homebrew. System Python is 3.9 and is not used; Python 3.13 was installed with Homebrew. Node 26. No Docker, QEMU, GNS3 or IOS images.

**Emulation.** CML needs an x86-64 host and a licence. GNS3 needs a server and IOS images that the learner is licensed to use, and x86 images need emulation on Apple Silicon with 8 GB. Cisco Packet Tracer is installed, but no documented way to drive and grade it from ZainSim was investigated. Decision: own deterministic simulator, labelled as simulation everywhere.

**Decisions**
- One process serves API and interface.
- Lab state is rebuilt by replaying commands; no pickled state.
- Checks read network state, not typed text.
- Unanswered questions score zero but are not evidence about a skill.
- Retest items are separate from the trials so that they do not expose trial tasks.

**Found and fixed during testing**
- Leaving configuration mode was counted as a configuration change and cancelled verification credit. Changes are now detected by comparing configurations.
- Debounced autosave merged quick answer changes and lost history. Discrete changes are now queued individually.
- The console lost focus when the open device's tab was selected again.
- An exhibit joined a trunk to an access port and expected traffic to pass; PVST+ would block it. Exhibit and simulator corrected.
- A question relied on HSRP preemption between equal priorities, which is ambiguous in practice; replaced.
- Interface: link ends off centre, phone overflow in the exam, unreadable labels in tall topologies.

**Open problems**
- 191 of 360 trial tasks are conceptual and reviewed only by their author.
- STP path cost for EtherChannel follows a simplified table.
- Answer timestamps made offline show the time of arrival.

## 2026-11-30, later
The enlarged exhibit was broken in 1.0.0 although the browser test passed: the test only took a screenshot, and that screenshot had not been looked at. Cause: the view was fitted before the dialog had a size. Now fitted on every size change, and asserted.
