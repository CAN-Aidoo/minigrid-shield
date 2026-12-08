# Lead feasibility sign-off for PROTOCOL.md (experiment-lead role, held by the Research Director; 2026-12-08)
Reviewed: PROTOCOL.md at commit 243dbf0 (sections 3, 4.4, 6, 8), experiments/PILOT.md, experiments/sim/VALIDATION.md, analysis/POWER.md.
- Simulator, R* and the post-hoc shield exist and pass 40 tests (re-run by the Director after the workspace replacement: 40 passed).
- Compute: 2.78 days wall for the adopted 300-day plan (about 2.91 with the F7 error modes) against the 3-day cap, from MEASURED pilot
  rates (PPO 1,948 steps/s, 2.0x on 2 vCPU). Pre-ordered cuts exist. FEASIBLE, with small slack (about 3%).
- Not yet built (P2 work, before any scored run): commitment condition C (V15 must pass), forecast-free rollout shield, robust MPC
  (LP 11 ms/solve measured as a proxy), pinned requirements file. torch/SB3 must be reinstalled (workspace replaced; 63 s, 5.2 GB).
  None of these changes a frozen threshold; if building any of them forces one, it becomes a dated deviation before scored runs.
- Risk: the workspace can be replaced mid-run (it happened once today). Scored runs must write and commit results per job so a
  replacement loses at most the running job.
Sign-off: FEASIBLE, conditional on V1-V15 passing in P2. (theory-lead role: the R*/C derivations are checked numerically by V-checks;
no separate theory sign-off for a note-class letter.)
