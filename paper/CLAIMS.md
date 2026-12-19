# Claims-to-evidence table (paper-writer; revised 2026-12-17 on P3 analysis, commit ce71f45; held-out P4b complete 2026-12-19)
Strength: MEASURED (analysis/ output, macro in numbers.tex), SOURCED (lit/ or gate file), THEORY (theory/proof.md, self-checked,
no independent re-derivation at first; revised after independent review). All macros now generated.
| # | Claim (location) | Evidence | Strength |
|---|---|---|---|
| 1 | R* generalises Hussain Eq. (13) and the sequent-peak rule, not a new formula (Intro; III-B) | G0_addendum_hussain.md; V8 PASS | SOURCED |
| 2 | R* alone let avoidable shortfall through at reduced P_inv (Intro; III-B) | PROTOCOL.md:22-26; theory/proof.md EF1 | SOURCED; macros Vfifteen*, PinvLowKW in numbers.tex |
| 3 | Soundness (Prop. 1) and minimality w.r.t. F (Prop. 2) in the simulation model, proof sketch (III-C) | theory/proof.md, proof.tex, check_proof_out.json | THEORY (revised after independent review, theory/REVIEW.md) |
| 4 | Q1: 0 of 401,912 certified episodes, 700 days, bound 0.0043/day; MPC 0 of 297 (IV-A, abstract) | analysis/out/q1_p3.csv; QoneFailuresEval etc. | MEASURED (evaluation); held-out MEASURED (*Held macros) |
| 5 | Stress cell: A > tau_A outside the bound (IV-A) | analysis/out/stress_p3.csv | MEASURED |
| 6 | Q2: 0 of 9,508 distinct testable states survived; eps-invariant, 6 (kappa, d) settings; all broke at descriptive cut (IV-B) | analysis/out/q2_p3.csv; ALERTS AMBER 2026-12-17 | MEASURED; held-out MEASURED (*Held macros) |
| 7 | S <= 0 at every cell; G undefined; litre rule decided (IV-C, abstract) | analysis/out/q3_p3.csv; RESULTS.md | MEASURED |
| 8 | Q3 supported at all four kappa 1.2 cells at P3 (provisional); Delta F -105.8 to -440.9 L/day (IV-C, Table I) | q3_p3.csv; QthreeOverall | MEASURED; held-out MEASURED (*Held macros) |
| 9 | Fuel-vs-eps: near-free at eps 0-13, more than double at eps 92; LF cheap only by shedding (IV-C, abstract, conclusion) | fuel_curves_p3.csv; Fuel*/Unserved* macros (546 vs 258; LF 45.24 kWh/day) | MEASURED (point estimates) |
| 10 | In-loop point estimates below LF at eps 0, 13 (IV-C) | fuel_curves_p3.csv (FuelInloop*) | MEASURED, descriptive, no test |
| 11 | Q4: S <= 0 at kappa 0.5; Delta F range (IV-D) | q3_p3.csv | MEASURED, exploratory |
| 12 | Q5 between-policy SDs; chi-square sensitivity upper limits above bootstrap (IV-E) | analysis/out/q5_p3.csv | MEASURED, descriptive; held-out MEASURED (*Held macros) |
| 13 | MPC limit hits 54%, gap rule met in 10 cells, classifier undefined (IV-C) | mpc_p3.csv, mpc_class_p3.csv | MEASURED, exploratory |
| 14 | Prior-work characterisations (II) | sources.csv rows 2, 3, 5, 32, 33; G0_charter cond. 6 | SOURCED |
