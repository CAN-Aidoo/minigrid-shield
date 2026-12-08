# Research question
For an off-grid solar-battery-diesel minigrid, can a closed-form physics shield on battery state of charge, inverter power and generator limits let a learned dispatch policy reduce diesel fuel and unserved energy relative to a rule-based dispatcher while never violating those limits, including when solar and load forecasts are wrong?

Author (accountable): Clement Aidoo, CANLABS · Recorded: 2026-12-08 · Class: note
Provenance: topic 4 ("offline safe RL for off-grid solar minigrids") of the author's August 2026 topic list. The author chose it on
2026-12-08 ("go minigrid") after advice that it carries the P5/P7 shield method into a second domain. The one-sentence wording above
was drafted by the Research Director from that choice; the author confirms or edits it at G0.
Context: Builds on CANLABS P5 (physics guards for residual policies at breakaway, doi:10.31224/8603) and P7 (certified fast lifting,
doi:10.31224/8685): closed-form shields that certify a learned controller's actions. This project tests whether the same idea holds in
power systems, using the author's B.Sc. in Electronics and Electrical Engineering (UENR) and the Ghana off-grid context. Resources:
cloud workspace only (2 vCPU, 7 GB RAM, Linux, pip and GitHub reachable; most other hosts, e.g. NASA POWER, blocked from the shell).
No GPU, no hardware, no budget. Author's laptop is not needed. Deadline wish: finishable quickly (the author asked for a paper he can
finish). Co-authors: none. bytes-per-word is paused (2026-12-08); P4 revision and P6 venue are open.
Gaps: irradiance and load data source not yet chosen (candidates: data reachable via pip or GitHub, or files the author downloads).
- 2026-12-08: G0 approved by the author (typed in chat): original wording confirmed, "offline" = off-grid; revised question approved; class note (L-CSS letter); synthetic 5-minute PV and load primary; charter conditions 1-9 apply.
