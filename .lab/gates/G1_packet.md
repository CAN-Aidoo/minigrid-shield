# G1 Protocol frozen: Certified battery reserve for learned minigrid dispatch
Date: 2026-12-08   Paper class: note (IEEE L-CSS letter)   Budget used: 9/12 spawns logged in .lab/BUDGET.md (labcheck counts 8; the protocol-architect and statistician were resumed, not re-spawned)
Decision requested: **freeze PROTOCOL.md** (approve G1) with decisions D1-D5 as written, or flip any of them first.
Commit (see git log for the final freeze commit; first packet commit 8c89645 pushed 2026-12-08T09:31:50Z): 243dbf0 (pushed to github.com/CAN-Aidoo/minigrid-shield; the push time is the public timestamp)
Read these first: this file, `PROTOCOL.md` (sections 1, 2, 4.2, 9), `analysis/POWER.md` (independent review section), `.lab/gates/G1_charter.md`, `experiments/FEASIBILITY.md`.
Charter steward verdict: see `.lab/gates/G1_charter.md`
Authorship and AI use: Clement Aidoo is the sole (human) author; AI assistance disclosed with the Charter AI-use statement.

## Question (verbatim, approved at G0)
See PROTOCOL.md section 1 (copied verbatim from .lab/gates/G0_packet.md).

## What is frozen
- Q1 soundness (zero avoidable shortfall inside eps, per-day exact bound), Q2 tightness (reserve lowered 1.05 x one step's energy
  must break under the worst error sequence), Q3 fuel give-back (RL + (R*, C) vs RL + forecast-free rollout shield vs robust MPC,
  relative to load-following and unshielded RL; margin 10 pp; confirmatory family = kappa 1.2 at eps {0, 13, 53, 92} kW, 4 tests,
  Bonferroni 98.75%; kappa 1.0 descriptive (forecast-free certification is impossible there, so it would pass by construction);
  kappa 0.5 exploratory. Power 0.80 at 300 days, false refutation 0.003 per cell. NOTE: calibration predicts the forecast-aware
  reserve is LARGER than the forecast-free one at eps 92 kW, so the realistic Q3 outcome is "mixed" or "refuted"; that is a
  publishable result (a naive forecaster does not pay for itself under certification), not a failure of the project), Q4 exploratory undersized generator.
- Grid: eps {0, 13, 53, 92} kW (from calibration days 300-399 only) x d {2, 6} steps x kappa {1.2, 1.0, 0.5}; 8 PPO seeds,
  1.5M steps; 300 evaluation + 300 held-out days (MPC 100 + 100). Held-out defined in heldout/README.md, NOT generated.
- Discriminating design (PROTOCOL 4.2): forecast-conditioned vs forecast-free reserves differ by tens of kWh at kappa 1.2 and the
  forecast-free certificate is impossible at kappa 1.0; robust MPC separates "certificate costly" from "policy poor"; soundness and
  tightness are tested with random and adversarial inner policies, independent of RL quality; a labelled stress cell (errors up to 2 eps).
- Validation V1-V15 with tolerances; exclusion and crash rules; "a counterexample is a result, not a crash".

## Pilot runs (development data only, labelled pilot)
experiments/PILOT.md (PPO timing), analysis/power.py shieldcheck (found the power-limited gap that led to condition C).

## Sign-offs
- Statistician (independent): signed with conditions F1-F13, all applied; countersigned the adopted design (4-test family,
  300 days) on 2026-12-08, condition (power sentences in PROTOCOL 4.4 and 7) applied.
- Charter steward: APPROVE-FOR-HUMAN with conditions (.lab/gates/G1_charter.md); fixes DF1-DF10 applied.
- Lead feasibility: experiments/FEASIBILITY.md, FEASIBLE conditional on V1-V15 in P2.

## Open alerts (verbatim from .lab/ALERTS.md)
- AMBER 2026-12-08 literature-scout near-neighbour nekoei2025shielded (arXiv:2512.01046): shielded RL on remote wind-battery-genset microgrid, guaranteed constraints, 24% fuel cut vs industry heuristic; narrows novelty to closed-form + solar + forecast-error sweep + unserved energy lit/landscape.md:52
- AMBER 2026-12-08 novelty-analyst new near-neighbour looney2026readiness (arXiv:2610.40078): necessary-and-sufficient battery readiness boundary under bounded PV/load error, infeasible regime and cost premium measured; narrows our delta to closed form + learned policy + start delay/undersized genset + fuel give-back curve .lab/gates/G0_novelty.md:58
- AMBER 2026-12-08 charter-steward Hussain, Bui, Kim 2018 n-interval battery cut (Eq. 13) "varies with forecast net load" and is benchmarked in arXiv:2610.40078 Table 2: closest published analogue of R*, still unopened; must be opened before G1, not G3 .lab/gates/G0_novelty.md:59
- AMBER 2026-12-08 protocol-architect R* shield lets power-limited (inverter-capped) avoidable shortfall through while the generator starts: 9/20 DEV days at P_inv 90 kW, max 29.97 kWh (power.py shieldcheck); calibration N_max 120.71 kW > P_inv 120 kW; commitment condition C added as V15, author decision D1 PROTOCOL.md:20
- AMBER 2026-12-08 statistician independent review: Q3 planned power ~0.9 assumes independent day noise per policy; with shared evaluation days and the two-way bootstrap it is 0.47 (worst case) at 100 days, 0.76 at 300; 13 PROTOCOL fixes F1-F13 needed before G1 analysis/POWER.md:83

## Decisions for the author (recommended option already written into PROTOCOL.md section 9)
1. D1 certificate: two-part (R*, C) [recommended], or R* alone with the claim restricted to energy shortfall.
2. D2 give-back margin: 10 percentage points of the unshielded saving [recommended].
3. D3 where the fuel refutation (G0 clause 3) is tested: kappa 1.2 at all four eps including the realistic 92 kW, 4 tests
   [recommended; this is where the clause can actually fail]. Alternatives (not adopted): the earlier 6-cell family
   (kappa 1.2 and 1.0 at eps 0/13/53, which skips 92 kW and includes 3 cells that pass by construction), or 8 cells adding kappa 0.5.
   Approving D3 means accepting that clause 3 is not tested at kappa 1.0 (descriptive) or kappa 0.5 (exploratory).
4. D4 realistic eps reference: day-ahead persistence forecast (92 kW) [recommended].
5. D5 300 evaluation + 300 held-out days (2.78-2.91 days compute) [recommended], or 100 days with power stated as 0.47-0.9.

## Commands
- Approve: `/canlabs-research-os:lab-gate approve G1 <conditions>`
- Reject: `/canlabs-research-os:lab-gate reject G1 <reason>`
