# Architecture

```
browser (React) --HTTP/JSON--> FastAPI (127.0.0.1:3000) --> SQLite (data/zainsim.db)
                                  |
      exam.service  <- rules, clock, autosave, events, finalisation
      grading       <- pure functions, versioned scoring
      analytics     <- diagnostics, segments, benchmarks
      labs.provider <- LabProvider interface -> SimProvider -> netsim
```

## Lab Engine
`LabProvider`: create, exists, prompt, execute, capture, validate, destroy, capability. Reset increments an epoch and recreates the lab. State is event-sourced: topology plus recorded commands rebuild the same network after a restart, and the command log is the evidence. Checks (`labs/checks.py`) read network state, so any valid configuration passes. Failure tests run on a clone.

## Simulator
`engine.converge()` recomputes, in order: physical links, EtherChannel, DTP outcome, per-VLAN STP (with BPDU Guard and inconsistencies), Layer 3 interface state, broadcast domains, HSRP, OSPF neighbours and DR/BDR, SPF, routing tables. HSRP, DR/BDR and OSPF router ID keep their previous state, so non-preemptive behaviour is real. Pings are forwarded hop by hop in both directions with ARP resolution and proxy ARP. Convergence is instantaneous.

Where behaviours vary between platforms, the model follows the notes: new SVIs start shut down, and equal HSRP priority never preempts.

## Request rules
All attempt mutations hold one process lock and one transaction. This suits one learner on one Mac; it is not designed for many concurrent users.

## Finalisation
Collect lab evidence, grade each item, store `question_scores`, `attempt_scores`, `benchmark_results` and `skill_diagnostics`, close labs. All later writes to the attempt return 409.
