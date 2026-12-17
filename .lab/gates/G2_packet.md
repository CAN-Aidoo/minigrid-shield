# G2 Results: Certified battery reserve for learned minigrid dispatch
Date: 2026-12-17   Class: note (IEEE L-CSS letter)   Budget: 12/12 instances used (further work resumes existing agents)
Decision requested: **approve G2**, which unlocks the single held-out confirmation run (P4b), or stop/redirect.
Commit: 6686077 (pushed). Read first: this file, `.lab/gates/G2_audit.md`, `analysis/RESULTS.md`, `paper/main.pdf`.

## Audit
PASS with findings (7 minor, no major/fatal; `.lab/gates/G2_audit.md`). Fresh clone rebuilds every CSV, figure and RESULTS.md
byte-identically; 6 random jobs re-run from scratch match (MPC: fuel/U match, solver timing statistics host-dependent);
22/22 macros match independent computation. Fixed since: m2 (numbers.tex from a clean tree), m5 (post-P3 analysis corrections
disclosed as a dated deviation), m6 (deviation index), m7 (held-out README). Open minor: m1 (24 manifests reference rebased
commits; code hashes still match published code), m3 (MPC timing host-dependent; stated in paper), m4 (file placement).

## Timeline
G1 approved 2026-12-08 09:45Z; last pre-run deviation 14:59Z; first scored result 16:50Z. Held-out days (>= 1,000,000) appear in
no results file. Disclosed incidents: a dry run touched 3 evaluation-day jobs with throwaway policies (removed, outputs never read);
a driver stall (time only).

## Results (evaluation stage, 700 days, 8 PPO seeds x 2 d per cell; synthetic simulation only)
- **Q1 soundness: supported.** 0 avoidable shortfall in 401,912 certified episodes over 700 days; exact 95% upper bound per day
  0.0043. Matches Theorem 2 (theory/proof.md), so Q1 is an implementation check of the theorem.
- **Q2 tightness: supported.** 0 of 9,508 distinct testable states survived a reserve lowered by 1.05 x one step's energy
  (6 (kappa, d) settings; the worst-mode replay is eps-invariant, so this is not a test across eps).
- **Q3 price of certification: supported by the frozen litre rule, with a material caveat.** The unshielded PPO saved no fuel
  versus load-following in any cell (S <= 0), so the pre-registered ratio G is undefined; the frozen litre rule decided. At all
  four kappa 1.2 family cells, RL + (R*, C) burned less fuel than RL + forecast-free shield (Delta F -106 to -441 L/day, 98.75%
  upper bounds < 0); neither shield shed load. Descriptively: certification is nearly free at eps 0-13 kW and removes RL's
  load shedding; at the realistic eps 92 kW (naive persistence forecast) it more than doubles fuel; load-following looks cheap
  there only because it sheds about 45 kWh/day.
- **Q4 (exploratory), Q5 (descriptive), MPC (exploratory):** see RESULTS.md and analysis/out/.
- Q3 overall is "supported at P3 (provisional)": per PROTOCOL 5.7 a claim enters the abstract only if both stages agree.

## Deviations
Five dated entries in PROTOCOL.md (index in .lab/DEVIATIONS.md): DP1(a)+DP2, W1-W3, DP3, DP3 sizing (all before any scored
result, author-approved), and the 2026-12-17 post-P3 analysis corrections (no confirmatory rule changed).

## Plan for the single held-out run (P4b)
- What: the same 16 policies per cell and every controller, on held-out days 1,000,000-1,000,699 (MPC 1,000,000-1,000,019;
  Q2 1,001,000-1,001,019); 724 jobs; no retraining; frozen code (after a minimal driver change that enables P4b only when
  .lab/gates.json shows G2 approved, verified and committed before the first held-out job).
- How: the existing hourly resumable scheduled task, about 1.5-2 days of sessions; then `make all` (two-stage analysis).
- What would change the claims: any held-out Q1 counterexample (refutes soundness as implemented); any Q2 survivor; any
  family cell where Q3 flips (refuted or insufficient) -> Q3 overall "mixed" and the abstract drops the Q3 claim; Q5 and
  descriptive curves are reported for both stages.

## Commands
- Approve: `/canlabs-research-os:lab-gate approve G2 <conditions>`
- Reject: `/canlabs-research-os:lab-gate reject G2 <reason>`
