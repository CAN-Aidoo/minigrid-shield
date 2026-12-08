# POWER: sample size, precision and analysis design for PROTOCOL.md sections 4-5

Signed: **statistician role (same instance as protocol-architect)**, 2026-12-08. Independent statistician review: last section of this file
(2026-12-08; edits it made to sections 3-6 are marked "[review]").

> **Adopted design (G1), 2026-12-08, statistician.** PROTOCOL.md at commit 6c3918a adopts: (D5) 300 evaluation + 300 held-out
> days for the non-MPC controllers (seeds 500-599 and 800-999; 1,000,000-1,000,299), robust MPC 100 + 100, Q2 20 + 20 days;
> (D3) clause-3 confirmatory family = κ 1.2 at ε in {0, 13, 53, 92} kW, pooled over d, **4 tests, Bonferroni 1 - 0.05/4 = 98.75%**
> two-sided intervals for every Q3 decision and for the S switch; κ 1.0 cells descriptive (95%), κ 0.5 exploratory.
> MEASURED at that design (`python3 -I analysis/power.py sensitivity`, two-way bootstrap, whole paired day SD shared = worst case,
> S/LF 0.10, cv_c 0.01, 8 seeds): half-width 7.6-8.5 pp; P(support | ΔG = -0.10) = **0.80**; per-cell false refutation at ΔG = 0
> **0.003** (familywise <= 4 x 0.003 = 0.012); P(refute | ΔG = +0.20) = 1.00. Sensitivity at 300 days, 98.75%: cv_c 0.005 -> 0.98,
> cv_c 0.02 -> 0.34 (false refutation 0.013); S/LF 0.05 -> 0.20 (false refutation 0.022 per cell, above the nominal one-sided
> 0.00625: the percentile bootstrap of a ratio with a small denominator under-covers; this MC does not model the litre switch,
> which takes over when S is not significantly positive). Budget 480,049 cpu-s = 2.78 days wall, slack 7.4% (2.25 days with the
> fast forecast-free equivalent). Q1 per-distinct-day bound with zero failures: 0.0099 per stage, 0.0050 pooled.
> **Superseded** (kept as the planning record, not the plan): the 100-day basis in section 3 ("averaged over 100 days", Q1
> "per distinct day <= 0.030 (100 days per stage)", the per-episode/per-cell-day bounds as headline, Q2 per-state bound as
> headline), the 6-test / 99.17% family and the independent-day power table with "8 give about 0.9" in section 3, the 6-cell
> family in section 4, and "2.44 days" in section 6. The review section's 6- and 8-test rows are superseded by the 4-test rows.
Code: `analysis/power.py` (run `python3 -I analysis/power.py all` from the repo root; 65 s on this 2-vCPU workspace [review];
writes `analysis/design_calibration.json`). Every number below marked MEASURED is printed by that command. Numbers marked
ASSUMED are planning assumptions with a sensitivity range. Nothing here uses evaluation or held-out days, and no controller
outcome (fuel, unserved energy) of an RL policy is computed. The only controller runs are the load-following (LF) baseline and
LF under the two shields on calibration days 300-399, used for scale and for one standard deviation (its mean is not printed).

## 1. Units of analysis, pairing and blocking
- **Day** (one 288-step synthetic episode) is the block. Every controller in a cell runs on the same days with the same
  forecast-error sequence (common random numbers; the error sequence is the same draw scaled by ε across ε levels).
- **Policy** (one PPO training seed, in one (ε, d, κ) cell) is the replication unit for anything learned. Days are repeated
  measures nested in a policy, so days are never counted as independent replicates of an RL claim (no pseudo-replication).
- **Primary Q3 contrast is paired within policy**: the R* shield and the forecast-free shield are applied after training to the
  *same* unshielded policy weights. Seed-to-seed training variance cancels in the contrast; only the policy-by-shield interaction
  remains. For pooling, units are i = (seed, d): 8 seeds x 2 d levels = 16 per (κ, ε).
- Q1 and Q2 are zero-failure claims about a deterministic certificate. Their "sample size" is the search effort, reported as an
  exact one-sided 95% upper bound on the failure rate when zero failures are seen: 1 - 0.05^(1/n).

## 2. Design calibration (MEASURED, calibration days 300-399; rules fixed in PROTOCOL 3-4)
- ε anchors from day-ahead persistence of net load: q95 |error| on zero-PV steps 12.63 kW -> **ε_low = 13 kW**; q95 on all steps
  91.19 kW -> **ε_real = 92 kW**; **ε_mid = ceil((13+92)/2) = 53 kW**; ε_0 = 0. Coverage on calibration days: ε_low covers 68.5%
  of steps and 0% of whole days; ε_mid 87.1% of steps, 0% of days; ε_real 95.1% of steps, 2% of days. (So a persistence
  forecaster almost never satisfies the "every step inside ε" premise for a whole day; this goes into the threats and the claims.)
- Forecast-free history bounds: N_max = 120.71 kW, r_max = 125.64 kW per step (a cloud edge removes PV within one step), so the
  forecast-free worst case is N_max from the next step on.
- κ_u by the pre-stated rule (largest κ < 1 with median daily max R*/soc_max >= 0.8 at ε_low, d = 6, and R* infeasible on <= 10% of
  days at ε = 0 for both d): **κ_u = 0.5** (0.89 at ε_low, d 6; 0% infeasible days at ε = 0). κ = 0.6 fails (0.73).
- κ = 1.2: forecast-free reserve feasible at every sampled step (median 118.8 kWh at d 2, 160.7 kWh at d 6). κ = 1.0 and 0.5:
  forecast-free reserve infeasible at every sampled step, so RL + forecast-free shield is identical to the fallback there.
- Clause-3 eligible (R* feasible on >= 50% of days for both d and median R* <= median forecast-free reserve): κ 1.2 and 1.0 at
  ε in {0, 13, 53}; κ 0.5 at ε in {0, 13}. ε_real is not eligible at any κ (R* infeasible on 95-100% of days).

## 3. Per question

### Q1 soundness (zero avoidable shortfall inside ε)
- Estimator: count of certified episodes with avoidable shortfall A > 1e-6 kWh; reported with the exact 95% upper bound.
- Effort (MEASURED feasible-day fractions x planned episodes; an upper estimate because the soc0 >= R*_0 condition is applied
  later): per stage about **48,300 certified R*-shielded episodes** over about **1,473 certified cell-days** (8 post-hoc RL
  policies, 5 in-loop RL policies at κ >= 1.0, 5 random policies x 4 error modes, 1 robust MPC, per certified cell-day).
- Precision if zero failures: per episode <= 6.2e-5; per cell-day <= 2.0e-3; per distinct day <= 0.030 (100 days per stage).
  The per-day bound is the honest one for "a new day", because episodes on the same day share the scenario. Target met: the
  design can show a per-cell-day failure rate below 0.5% at 95% confidence, at negligible compute.

### Q2 tightness / necessity (adversarial)
- Estimator: share of testable states where lowering the reserve by 1.05 x one step's energy (P_inv dt / η_d = 10.53 kWh)
  does **not** produce extra shortfall under the worst-case sequence inside ε.
- Effort: 20 days x 96 times x 3 generator states = 5,760 states per cell; about **84,800 testable states per stage** (MEASURED
  feasible fraction; floor and infeasible states excluded later). Upper bound if all break: non-breaking share <= 3.5e-5.

### Q3 fuel give-back (primary: post-hoc shields on the same unshielded policy)
- Estimator per eligible (κ, ε), pooled over d: ΔG = mean_i(F_R*,i - F_ff,i) / mean_i(F_LF,d(i) - F_RL,i), i over 16 policies,
  F = fuel-adjusted litres per day averaged over 100 days. Interval: hierarchical percentile bootstrap (resample policies, paired
  across shields; resample days, shared across controllers), 10,000 resamples, seed 20261208, at the Bonferroni level
  1 - 0.05/6 = 99.17% (two-sided) for the 6-test primary family. [review] Two-way bootstrap made exact: in each replicate the
  16 policy indices and the 100 day indices are drawn independently with replacement, and the same day indices are used for
  every policy and every controller (numerator and denominator). Replicates whose denominator is <= 0 are kept with ΔG = +inf.
  No Holm step and no p-values decide anything (see 4).
- Margin m = 0.10 (10 percentage points of the unshielded policy's saving). [review] The ratio rule is used at a cell only if
  the 99.17% lower bound of the saving S = F_LF - F_RL is > 0; otherwise (S not significantly positive at the family level,
  including S < 0, where the sign of ΔG would flip) all three decisions are made on the litre contrast ΔF = F_R* - F_ff with
  m_L = 0.01 x mean LF fuel of that (κ, ε) cell (pooled over d, same stage's days). 0.01 x LF equals 10 pp only when
  S/LF = 0.10; when S is smaller the litre margin is the more lenient one, and the report says so.
- Monte Carlo of exactly this estimator (`q3_mc`, 400 replicates x 1,000 bootstrap resamples). Inputs: LF fuel 254.8 L/day at
  κ 1.2 (MEASURED); day-level SD of a paired shield contrast 8.07 L (MEASURED proxy: LF under R* vs LF under the forecast-free
  shield, κ 1.2, d 6, ε 13); RL saving S/LF in {0.05, 0.10, 0.20}, between-seed SD of RL fuel cv_seed in {0.02, 0.05} x LF,
  policy-by-shield SD cv_c in {0.005, 0.01, 0.02} x LF (all ASSUMED; the pilot has one converged seed, so no measured value
  exists; the 300k-step returns of 3 pilot seeds differ by about 10% of return, which bounds cv_seed loosely from above).
- Results (central assumption S/LF = 0.10, cv_c = 0.01):

| Seeds | cv_seed | Half-width (pp) | P(support \| ΔG = -0.10) | P(refute \| ΔG = 0) | P(refute \| ΔG = +0.20) |
|---|---|---|---|---|---|
| 5 | 0.02 | 8.0 | 0.74 | 0.000 | 1.00 |
| 5 | 0.05 | 10.0 | 0.70 | 0.000 | 0.99 |
| 8 | 0.02 | 6.5 | 0.91 | 0.000 | 1.00 |
| 8 | 0.05 | 7.5 | 0.89 | 0.000 | 1.00 |
| 10 | 0.02 | 6.0 | 0.94 | 0.000 | 1.00 |
| 10 | 0.05 | 6.6 | 0.95 | 0.000 | 1.00 |

  Full table (54 rows) printed by `power.py power`. False refutation (ΔG = 0) stays <= 0.025 in every row.
- [review] **Caveat: this Monte Carlo draws the day noise independently per policy** (`q3_mc`, day_sd / sqrt(100) per unit), but
  every policy is evaluated on the same 100 days, so the day component of the contrast is shared and does not average out over
  policies. `power.py sensitivity` (`q3_mc_crossed`, two-way bootstrap, worst case = the whole measured 8.07 L paired day SD
  shared) gives, at the central assumptions and 8 seeds, MEASURED: half-width 10.3-11.3 pp and P(support | ΔG = -0.10) = 0.47
  with 100 days; 0.66 with 200; 0.76 with 300; 0.80 with 400 days (false refutation <= 0.007 throughout). With half of the
  day variance shared: 0.70 at 100 days. The truth lies between 0.47 and the 0.89-0.91 above. Days are cheap and seeds are not:
  300 evaluation days per stage for the non-MPC controllers (MPC stays at 100) costs 480,049 cpu-s = 2.78 days wall, slack
  7.4% under the 3-day cap (MEASURED, `power.py sensitivity`). See review item F3.
- **Decision: 8 unshielded seeds per cell.** 5 seeds give power 0.70-0.74 to detect a forecast-conditioning advantage equal to
  the margin; 8 give about 0.9; 10 add little for 25% more training. Shield-in-the-loop variants (secondary, descriptive) keep 5.
- Weak spot: if the unshielded RL saving is small (S/LF = 0.05) precision collapses (half-width 8-35 pp at 8 seeds, power 0.07-0.79; the ratio
  has a small denominator). The pre-registered litre fallback covers the case where S is not significantly positive; if S is
  positive but small, the report must say that ΔG is imprecise. If cv_c = 0.02, power drops to about 0.3: Q3 would then be
  reported as inconclusive rather than re-run with more seeds (no optional stopping).
- Robust MPC give-back G_MPC: MPC is deterministic per day; its interval comes from the RL denominator (policies) and days.
  No separate power target; it is a classifier input (PROTOCOL 5.3), reported with 95% intervals.
- κ = 1.0 primary tests: the forecast-free shield equals the fallback there (MEASURED), so ΔG is expected to be large and
  negative; power is not the issue, the test documents the regime.

### Q4 undersized regime (exploratory)
- No confirmatory test, so no power target. Descriptive precision: per-cell 95% bootstrap intervals over 16 policies and 100 days.

## 4. Multiplicity
- Primary family: Q3 ΔG at 6 (κ, ε) cells (κ in {1.2, 1.0} x ε in {0, 13, 53} kW), **Bonferroni** at familywise α = 0.05:
  every decision (support, within margin, refute; ratio or litre rule; and the S check that picks between them) uses two-sided
  99.17% bootstrap intervals. [review] Holm is not used: decisions are interval-based and Holm has no simple compatible
  interval, so reporting Holm-adjusted p-values beside Bonferroni intervals could give two different answers for one cell.
  If the two κ 0.5 eligible cells join clause 3 (review item F5), the family is 8 and the level 1 - 0.05/8 = 99.375%.
- Q1 and Q2 are zero-tolerance claims: one counterexample refutes; more looks make refutation easier, which is the conservative
  direction, so no correction.
- Everything else (G curves, crossover bracket, MPC classification, in-loop variants, unserved energy, compute time, Q4,
  stress cell) is secondary or exploratory: unadjusted 95% intervals, labelled.

## 5. Risks
- Too few clusters: 8 seeds per cell is a small number of training replicates; percentile bootstraps on 16 units under-cover
  slightly. Mitigation: [review] a paired one-sample t-interval (df = n_units - 1) on the per-policy litre contrast
  F_R*,i - F_ff,i (each policy's 100-day mean) is reported beside the bootstrap as a sensitivity check (Welch is a two-sample
  test and does not fit a paired contrast); a disagreement in decision is reported, the bootstrap decision stands.
- Ratio instability: small denominators (see Q3 weak spot).
- Floor/ceiling: Q1 counts are at a floor of zero by design; that is the claim, not a defect. G can exceed 1 (shield uses more
  fuel than LF) or be negative; no truncation.
- Dependence: days shared across cells and controllers (intended pairing); episodes on one day are not independent, so the per-day
  bound is reported next to the per-episode bound.
- Heteroscedasticity across κ: each (κ, ε) is analysed separately; no pooling across κ.
- Planning inputs: cv_seed and cv_c are ASSUMED; S/LF is ASSUMED (the pilot reported no fuel). If the realised cv_c is larger,
  Q3 loses power; this is accepted and stated, not fixed by adding seeds after seeing data.

## 6. Compute (MEASURED pilot rates, `power.py budget`)
Grid 4 ε x 2 d x 3 κ = 24 cells; 1.5M PPO steps per run; 8 unshielded seeds in 24 cells; in-loop R* 5 seeds in 16 cells (κ >= 1.0);
in-loop forecast-free 5 seeds in 8 cells (κ = 1.2); 100 evaluation + 100 held-out days; robust MPC MILP planned at 5x the
measured LP time (UNVERIFIED factor); 10% rerun allowance. Total 421,621 cpu-s = **2.44 days wall** on 2 vCPU (cap 3 days =
518,400 cpu-s; slack 18.7%). 1.99 days if the forecast-free shield uses the validated fast equivalent (V17) [review: was 1.98;
`budget` applied the 10% rerun allowance to evaluation steps too, fixed in `power.py`].

## Sign-off
Sections 4-5 of PROTOCOL.md are consistent with this file as of 2026-12-08: statistician role (same instance as
protocol-architect). Superseded by the independent review below, which lists the PROTOCOL edits still needed.

## Independent statistician review (2026-12-08)
Reviewer: statistician (independent instance; did not write PROTOCOL.md or the sections above). Read: brief and contract,
`.lab/STATE.md`, `.lab/ALERTS.md` (no RED), `.lab/OWNERS.md`, `.lab/QUESTION.md`, `.lab/gates/G0_packet.md`, `.lab/gates/G0_charter.md`
(condition 2, line 57), `PROTOCOL.md` sections 1-5 (and 7-9 where they restate thresholds), this file, `analysis/power.py`,
`analysis/design_calibration.json`, `experiments/sim/scenario.py` (seeding and error modes), `experiments/sim/driver.py` (soc0).
**Re-run (MEASURED):** `python3 -I analysis/power.py all`, 52 s before and 65 s after adding `sensitivity`. Every number quoted in
sections 2, 3 and 6 above and in PROTOCOL 2-4 reproduces exactly (ε {0, 13, 53, 92}; coverage 68.5/87.1/95.1% of steps, 0/0/2% of
days; N_max 120.71, r_max 125.64; κ_u 0.5 (0.89; κ 0.6 0.73); eligibility map; LF 254.8 L/day, paired day SD 8.07 L; Q1 48,302
episodes, 1,473 cell-days, bounds 6.20e-5 / 2.03e-3 / 0.030; Q2 84,845 states, 3.53e-5; Q3 table rows incl. 10 seeds 6.0/0.94 and
6.6/0.95; budget 421,621 cpu-s, 2.44 days, slack 0.187; shieldcheck 9/20 at 90 kW, max 29.97 kWh). `design_calibration.json` is
byte-identical after both re-runs (`cmp`). One change: fast-equivalent budget 1.983 -> 1.987 days after the bug fix (F10).

### PASS
- P1 Unit of analysis for Q3: the policy (seed x d), 16 per (κ, ε); days are repeated measures, not replicates; the two
  shields are applied post hoc to the same weights, so the contrast is paired within policy (`POWER.md:14-17`, `PROTOCOL.md:204-206`).
  No pseudo-replication in the Q3 estimator.
- P2 ε levels, N_max, r_max, κ_u and eligibility come from calibration seeds 300-399 only (`power.py:19`, `power.py:43-70`); the
  scenario RNG is seeded per seed (`experiments/sim/scenario.py:48`), and 300-399 is disjoint from DEV 0-299, evaluation 500-599,
  Q2 600-619, timing 700-709 and held-out >= 1,000,000 (`PROTOCOL.md:121-131`; V22 asserts it, `PROTOCOL.md:262`). The rules were
  fixed before computing and use no controller outcome except LF's SD (`power.py:147-161`). Charter condition 2 (`G0_charter.md:57`):
  fallback (`PROTOCOL.md:42-44`), margin (`PROTOCOL.md:66`), ε levels (`PROTOCOL.md:139-141`) and calibration set (`PROTOCOL.md:126`)
  are fixed in numbers, with no overlap with `heldout/`. Met, subject to D1-D4 being closed (F9).
- P3 Common random numbers: PV, load and the AR(1) error draw do not depend on ε (the error is the same draw scaled and clipped,
  `scenario.py:74-78`), so cells and controllers are paired by day as claimed (`POWER.md:12-13`).
- P4 Q1 bound formula: 1 - 0.05^(1/n) is the exact one-sided 95% Clopper-Pearson bound for 0/n (`power.py:251`).
- P5 Q4 is labelled exploratory in the table, 5.4 and the claim templates (`PROTOCOL.md:67`, `:215-216`, `:328`).
- P6 No optional stopping: no seeds or days added after results, final checkpoint, no HP search, bad policies never replaced
  (`PROTOCOL.md:95-96`, `:225`, `:302`). Outcome-independent population membership for Q1 (`PROTOCOL.md:50-52`, `:222-223`).
- P7 Error rates: false refutation of clause 3 at ΔG = 0 is <= 0.025 in all 54 rows of `q3_mc` and <= 0.007 in the crossed check.

### FIX (PROTOCOL.md: required before G1; listed for the protocol-architect, not edited by me)
- **F1 Holm vs Bonferroni** (`PROTOCOL.md:206`, `:289`; table `:66` and `:186` already say Bonferroni). Decisions use
  Bonferroni 99.17% intervals only; delete the Holm p-values. Fixed here in `POWER.md:56-60` and `POWER.md:106-110`.
- **F2 Litre fallback trigger and sign** (`PROTOCOL.md:66`, `:207-208`). "95% interval includes 0" misses S < 0, where ΔG flips
  sign and a costlier R* would read as "supported"; and at 95% up to 2.5% of replicates can have a non-positive denominator,
  which the 99.17% interval cannot handle. Use the 99.17% lower bound of S > 0 as the switch; state all three litre outcomes.
  The replicate rule (ΔG = +inf when the denominator <= 0) must be in 5.3. `POWER.md:61-65` now matches.
- **F3 Q3 power is overstated** (`PROTOCOL.md:186-187`, `POWER.md:66-92`). The planning MC treats the day effect as independent per
  policy; with the pre-registered two-way bootstrap and a shared day effect, power at 8 seeds x 100 days is 0.47 (worst case)
  to about 0.9 (`POWER.md:83-90`, `power.py:326-371`). Decide before G1: (a, recommended) evaluate the non-MPC controllers on 300
  evaluation and 300 held-out days (power >= 0.76 in the worst case; 2.78 days wall, slack 7.4%), keeping MPC and Q2 as they are;
  or (b) keep 100 days and state power as "0.47-0.9 depending on the shared day variance" in 4.4 and section 7.
- **F4 Q2 break threshold** (`PROTOCOL.md:65`, `:202`). A "break" at 1e-9 kWh lets numerical noise count as evidence for the
  hypothesis (necessity). Use τ_A = 1e-6 kWh, as for Q1 (INFERENCE, not measured: a tight R* lowered by 1.05 E_step should leave a shortfall
  far above 1e-6 kWh, so the change costs the hypothesis nothing). Also name the error mode that makes nhat in 5.2 (`worst`, as in `heldout/README.md`).
- **F5 κ 0.5 and clause 3** (`PROTOCOL.md:58-60` vs `:66`). The eligibility map marks κ 0.5 at ε 0 and 13 eligible, but the
  refutation rule tests κ in {1.2, 1.0} only; the question's clause 3 is not restricted by κ. Either (recommended) add those two
  cells to the clause-3 refutation check (family 8, 99.375%; support power falls by 0.02-0.03, `power.py sensitivity`), or say in
  section 2 and in D3 that clause 3 is not tested at κ 0.5 and why. Silence here is a goalpost the reader can see.
- **F6 Q3 aggregate decision undefined** (`PROTOCOL.md:29`, `:66`). Add: "Q3 is supported if every cell in the family is supported
  at both stages; refuted if the clause-3 rule fires at any cell (held-out confirmatory, evaluation reported at G2); otherwise
  mixed, reported cell by cell." Also replace "G >= 0.5" in `PROTOCOL.md:33-34` with the 5.3 classifier ("certificate costly").
- **F7 Q1 sample size, honest unit** (`PROTOCOL.md:64`, `:196-197`, `:187`). The per-episode (6.2e-5) and per-cell-day (2.0e-3)
  bounds are pseudo-replicated (episodes and cells on one day share the scenario); they stay descriptive. The headline is the
  per-day bound with n = number of distinct days with >= 1 certified episode in that stage (not 100 by assumption): <= 0.030 at
  100 days, 0.015 pooled over both stages if both are zero (0.0099 and 0.0050 with 300 and 600 days under F3a). That is enough
  to say "no counterexample in a search of this size", not to estimate reliability; the proof carries soundness. Recommended:
  add error modes `worst` and `bang` to the RL+(R*, C) post-hoc and MPC episodes in Q1 (only the random policies see them now,
  `PROTOCOL.md:114`, `:161`); ar1 errors rarely sit at +ε for long, so they barely stress the bound.
- **F8 Counterexample versus bug** (`PROTOCOL.md:64`, `:227-228`). Add: "A Q1 or Q2 counterexample is a result, not a crash. If a
  code fault is later found behind it, the counterexample is still reported as a refutation of the certificate as frozen at G1;
  the fixed certificate is reported as a dated deviation and cannot be the confirmatory result for that clause."
- **F9 Open decisions** (`PROTOCOL.md:331-337`). D1-D4 must be closed and written into the frozen text at G1; a protocol with open
  alternatives is not a pre-registration. D2 (m = 0.10) has no external anchor; acceptable, stated.
- **F10 Crash and cut rules** (`PROTOCOL.md:224-226`, `:297-300`). (i) Replace "more than 2 of 8 seeds fail even after replacement"
  with "fewer than 6 valid policies in either d cell of a (κ, ε): that (κ, ε) is reported as insufficient". (ii) Cut (3), 1.5M ->
  1.2M steps "for all jobs not yet started", would give primary cells a random mix of training lengths and contradicts "the primary
  design is never cut": run the 192 unshielded jobs first (permuted among themselves) and apply cut (3) to secondary jobs only.
  (iii) Section 4.1 `:166` "1.98 days" -> "1.99 days" (budget fix, `power.py:231-233`).
- **F11 Bootstrap and sensitivity wording** (`PROTOCOL.md:205-207`). Write the two-way bootstrap as in `POWER.md:56-59` (same day
  indices for every policy and controller). Replace "seed-level Welch t-interval" by "paired one-sample t-interval on per-policy
  litre contrasts" (`POWER.md:118-120`).
- **F12 Stage independence** (`PROTOCOL.md:233-235`, section 7). The held-out stage reuses the same 16 policies, so it confirms
  generalisation over days, not over training seeds; state this in section 7 (conclusion validity) and do not call the two
  stages independent replications.
- **F13 Signature line** (`PROTOCOL.md:5-6`): replace "independent statistician review pending at charter" with a pointer to
  this section and its verdict.

### FIX applied here (analysis/, owned by the statistician)
- `POWER.md`: Holm removed, Bonferroni-only decisions (`:56-60`, `:106-110`); litre switch at the 99.17% bound of S (`:61-65`);
  crossed-day caveat with measured numbers (`:83-90`); Welch -> paired t (`:118-120`); 1.99 days (`:134`); runtime; sign-off lines.
- `power.py`: new `q3_mc_crossed` and `sensitivity` (run by `all`); `budget(eval_days_non_mpc=...)` option; fast-equivalent budget
  no longer applies the rerun allowance to evaluation steps; docstring runtime corrected. Default outputs unchanged except 1.987.
- Not fixed, noted for the reproducibility auditor: `experiments/sim/__pycache__/*.pyc` are tracked by git and change on every
  run (`git status`).

### Sign-off
**Signed with conditions** (independent statistician, 2026-12-08): sections 4-5 of PROTOCOL.md are statistically adequate for G1
once F1, F2, F4, F6, F8, F9, F10, F11, F12 and F13 are made, F3 and F5 are decided (either option, written down), and F7's
per-day reporting rule is adopted. Until then this file is not a sign-off of the frozen protocol.

### Countersign (G1, 2026-12-08)
F1-F13 spot-checked as applied in PROTOCOL.md at commit 6c3918a (Holm removed :244; S switch at the family level :82, :246;
300 + 300 days :147, :150, :210; Q2 break at τ_A with mode `worst` :237-238; Q3 overall rule :82; Q1 per-distinct-day headline
:80, :229-231; counterexample-vs-bug :270; insufficient-cell rule :269; unshielded jobs first and cut (3) secondary only :222-224,
:349-351; same day indices :242; paired t :244; stage dependence :338; signature :5-7). FLAG-S1 recomputed at 98.75% (note at
the top of this file). Condition: PROTOCOL 4.4 and section 7 carry the recomputed numbers below before freeze; the analysis code
(`analysis/analyse.py`, not yet written) implements the two-way bootstrap, the 98.75% level and the 1e12 "+inf" sentinel for
non-positive denominators exactly as `power.py:q3_mc_crossed` does.
**Signed with conditions** (independent statistician, 2026-12-08): the condition is only the 4.4 / section 7 number update
(FLAG-S1); no other statistical objection to sections 4-5.

## Deviation confirmation (DP1(a) + DP2, 2026-12-08)
Statistician (independent instance). Read: PROTOCOL.md `## Deviations` (commit 49d3763) and section 8, `experiments/PLAN.md` sections 4-5,
`results/validation.json`, `results/pilot/mpc_incumbent_probe.json`. Commands (MEASURED): `python3 -I analysis/power.py mpc_days`
(30 s) and `python3 -I analysis/power.py all`. The frozen `design_calibration.json` is unchanged (restored from git after a re-run
overwrote it; `calibrate` now writes `design_calibration_rerun.json` and prints the differences). All frozen design constants
(ε levels, N_max, r_max, κ_u, eligibility) reproduce at HEAD. One planning input does not (finding N1 below).

### (a) Cuts (1)-(5): CONFIRMED
They are pre-registered, in the pre-registered order (PROTOCOL section 8), and triggered by measured cost (PLAN.md:40-43: 5.49 days
uncut, 2.59 with cuts 1-5; 3.09 with (4)+(5) only). The trigger is timing; no outcome was seen. (1)-(3) touch secondary in-loop
rows only. (5) drops a recommended F7 addition for the MPC only; random policies keep `worst`/`bang`. (4) is confirmed with the
precision cost stated in (c) and the wording condition W3.

### (b) Gap threshold (median <= 5%, p90 <= 10% per cell): CONFIRMED values, OBJECTION to scope (wording W1, W2 required)
- Values: accepted as fixed by the Director before any scored run. They must not be re-tuned: the DEV probe was already seen
  (`mpc_incumbent_probe.json`: median relative gap at the limit 36% at κ 1.2, 15% at κ 1.0, 0.9% at κ 0.5; p90 100%, 102%, 127%).
  So the gate will almost certainly read "MPC inconclusive (gap)" at κ 1.2 and 1.0. The paper must say this in advance, not as a surprise.
- Scope: the deviation gates the whole classifier. Suboptimality biases G_MPC **upward** only (an incumbent burns at least as
  much as the optimum). So it can fake "certificate costly" (lower bound of G_MPC >= 0.5). It cannot fake "policy poor" (upper
  bound of G_MPC < 0.5 still holds for the optimum). "Certificate cheap" does not use the MPC at all. Gating those two readings
  discards valid conclusions. Gate "certificate costly" only.
- Definition: HiGHS relative gap on an objective that is near zero or negative in many states (PLAN.md:21) is unstable. Report
  the absolute gap in litres beside it (median, p90 per cell). The decision stays on the relative gap as fixed.

### (c) 50 + 50 MPC days: classifier precision (MEASURED by `power.py mpc_days`; planning model, day SD of F_MPC - F_LF NOT MEASURED)
95% half-width of G_MPC near 0.5 (S/LF 0.10, cv_seed 0.05, 16 policies, two-way bootstrap):

| day SD of F_MPC - F_LF | 50 days | 100 days | 300 days | 50 vs 100 |
|---|---|---|---|---|
| 8.07 L (pre-C proxy) | 0.150 | 0.142 | 0.131 | x1.06 |
| 16.1 L | 0.217 | 0.179 | 0.146 | x1.21 |
| 32.3 L | 0.374 | 0.286 | 0.190 | x1.31 |
| 40.7 L (as-built proxy with C, N1) | 0.463 | 0.348 | 0.222 | x1.33 |

At 50 days, "certificate costly" (lower bound >= 0.5) needs a point estimate of about 0.65-0.96 and "policy poor" needs about
0.04-0.35 or less. With the as-built day SD, the classifier is close to uninformative at 50 days. It is secondary (5.3), so this is
acceptable, but it must be reported as such (W3).

### N1 (new; AMBER): the Q3 power basis no longer holds with condition C
The G1 power numbers used a paired day SD proxy of 8.07 L, measured before C existed. With the shield as built (P2 commit 04d84f7;
`shield_action(use_c=True)`), the same proxy is **40.71 L** (MAD-based 38.26 L; without C 8.07 L, so C causes it).
Q3 at 98.75%, 8 seeds, central assumptions (`power.py mpc_days`):

| share of day variance shared across policies | 300 days | 600 days | 1000 days |
|---|---|---|---|
| all (worst case) | 0.06 | 0.18 | 0.26 |
| half | 0.16 | 0.32 | 0.47 |
| quarter | 0.29 | 0.52 | 0.68 |

These are P(support | ΔG = -0.10). False refutation stays <= 0.013. PROTOCOL 4.4's "about 0.80 at 300 days" is therefore not
supported by the as-built shield. The design still controls false refutation, so clause 3 remains a valid test. Support at
ε <= 53 kW is now likely to read "inconclusive".

The proxy is an LF-based stand-in. The RL contrast and the shared share are unknown. They can be measured before any scored run
on DEV days only, with the pilot policy under both shields; no outcome is reported.

Options, for the human (a new dated deviation, outcome-blind, before scored runs):
- (i) Keep 300 days and state the lower power. PROTOCOL 5.6 already forbids adding seeds after results.
- (ii) Raise the non-MPC days. Measured non-MPC evaluation cost is 23,137 cpu-s for 300 + 300 days (PLAN.md:40). Linear scaling
  (arithmetic, not printed by a script) gives about +0.13 days wall for 600 + 600 and +0.31 days for 1000 + 1000, against
  2.59 days with cuts and the 3-day cap. This needs new seed ranges (< 1,000,000 for evaluation; held-out extension defined
  before G2).
- (iii) Do (ii) after measuring the shared share on DEV days with the pilot policy.

My recommendation is (iii) then (ii).

### Required wording (Director to append as part of the deviation, PROTOCOL `## Deviations`)
- **W1** Replace "a cell's MPC-class reading (classifier 5.3) is reported only if the median logged MIP gap in that cell is <= 5%
  and its p90 <= 10%; otherwise the classifier reads "MPC inconclusive (gap)" for that cell" with: "the reading "certificate
  costly" requires, in addition, that the median logged relative MIP gap over all MPC decisions of that cell and stage is <= 5%
  and its p90 <= 10%; otherwise that reading is replaced by "MPC inconclusive (gap)". "Certificate cheap" and "policy poor" are
  not gated (MPC suboptimality can only raise G_MPC). Decisions that end before the limit count with their final gap."
- **W2** Add: "The absolute gap (L, objective units) is logged and reported (median, p90 per cell) beside the relative gap. The
  development probe (results/pilot/mpc_incumbent_probe.json) showed median relative gaps at the limit of 36% (κ 1.2) and 15%
  (κ 1.0), so "certificate costly" is expected to be unreadable at κ >= 1.0; this was known before any scored run."
- **W3** Add: "With cut (4), every classifier quantity (G_R*, G_MPC, G_R* - G_MPC) is computed on the common MPC days (500-549;
  held-out 1,000,000-1,000,049), paired by day, with 95% two-way bootstrap intervals. G_R* on all 300 days is reported separately
  as in Q3. Planned 95% half-width of G_MPC at 50 days: 0.15-0.46 (analysis/POWER.md, deviation confirmation)."

### Verdict
**Confirmed with conditions** (statistician, 2026-12-08): cuts (1)-(5) confirmed and may apply. The gap values are confirmed;
the scope must change to W1-W3 before any scored run. N1 is raised as AMBER for a human decision before scored runs. It does not
block the cuts.

## DP3 sizing (2026-12-08)
Statistician (independent instance). Input: `results/pilot/q3_variance/variance_components.json` only (PILOT, development days
210-309, PPO seeds 11-15, κ 1.2, d 6, ε 13 and 92). I did not read, compute or print any fuel mean, saving or effect size from the
pilot table. The saving S is ASSUMED (S/LF 0.10 and 0.30, with LF = 254.8 L/day, the calibration value).
Command (MEASURED): `python3 -I analysis/power.py dp3` (3 min 54 s). Model: crossed policy x day. The numerator F_R*C - F_ff and the
denominator F_LF - F_RL each have policy, day and residual components from the pilot, drawn independently (their covariance was
not measured). Frozen two-way bootstrap, 98.75%, 200 replicates x 1,000 resamples, 16 units = 8 seeds x 2 d.

**Treatment of the unmeasured cells.** ε 0 uses the ε 13 components (closest cell; R* feasible on every calibration day at both).
ε 53 uses the component-wise maximum of ε 13 and ε 92 (conservative). d 2 is assumed equal to d 6.

**Measured components of the numerator** (SD, L/day): ε 13: policy 76.0, day 21.1, residual 15.9 (day share 0.07). ε 92: policy
51.1, day 95.0, residual 21.1. The policy term is a policy-by-shield interaction about 30 times the planning assumption
(cv_c 0.01 x LF = 2.5 L). It is estimated from 5 seeds (df 4); the 95% chi-square interval at ε 13 is 45.5-218.4 L, so even its
lower end dominates.

**Results:**
- SE of the litre contrast (normal approximation, 16 units) at N = 300 / 500 / 700 / 950:
  - ε 0 and 13: 19.0 at every N.
  - ε 53: 19.8 / 19.5 / 19.3 / 19.3.
  - ε 92: 13.9 / 13.5 / 13.3 / 13.1 L/day.
- Days barely move it. The 1/16 policy term (361 L² at ε 13) dwarfs the day term (1.5 L² at N = 300).
- Minimum detectable litre difference at power 0.80 and 98.75%: 63.5 L/day at ε 0 and 13 (25% of LF fuel), 64.3 at ε 53, 43.9 at
  ε 92 (17%). In give-back units that is about 250 pp of the saving if S/LF = 0.10, or about 83 pp if 0.30. The margin is 10 pp.
- Monte Carlo P(support | ΔG = -0.10): 0.01-0.07 in every cell, at 8 or 16 seeds and N 300 or 950. Interval half-width is
  127-189 pp at S/LF 0.10 and 33-60 pp at 0.30. That is the frozen test's false-positive level, so there is no power.
- Seeds as the lever (ε 13, day terms at N = 950):
  - Detecting a 25.5 L/day contrast (ΔG = -1.0 at S/LF 0.10) needs 100 units = 50 seeds.
  - Detecting the planned 2.55 L/day needs about 25,600 seeds.
  - One extra seed in the 8 family cells costs 8 x 8.2k = 65.6k cpu-s = 0.38 days wall. The cap leaves about 0.42 days at N = 300,
    which buys one seed.
- **Verdict on sizing: no N within the cap, and no seed count within the cap, gets near 0.80 for the pre-registered effect
  (ΔG = -10 pp).**

**What we can honestly promise for Q3:**
- Power 0.80 only for a give-back difference of at least about 64 L/day at ε 0-53 and about 44 L/day at ε 92 (17-25% of LF fuel).
- For the planned effect, Q3 will almost certainly read "inconclusive".
- The confirmatory value of Q3 therefore lies in clause 3 (refutation) only for large effects, plus the variance finding itself:
  give-back depends more on which policy is shielded than on the day.

**False refutation (validity, new).** With policy variance dominant, the 98.75% percentile bootstrap on 16 units under-covers. The
per-cell P(refute | ΔG = 0) is 0.020-0.030 (nominal one-sided 0.00625), so the familywise bound is up to 0.12 instead of 0.05.
Recommended fix (needs the author, as a deviation before scored runs): clause 3 fires only if, in addition, the paired one-sample
t-interval at 98.75% (df = n_units - 1) on the per-policy litre contrast F_R*C,i - F_ff,i lies above 0. The t-interval is already
pre-registered as a sensitivity check. Requiring it as well can only lower false refutation.

**Recommended N: 700 per stage** (2.83 days wall, about 6% slack; experiment-lead projection). Days do not help Q3, but they do
help:
- Q1: the zero-failure per-day bound falls from 0.0099 (300) to 0.0043 (700), and to 0.0021 pooled over both stages.
- The day-dominated secondary quantities: G_R* versus LF has a day share of 0.87-0.94, so its SE shrinks by about sqrt(300/700)
  = 0.65.
- Q1 at ε 92, where only 2% of R*+C episodes are certified.

If the Director wants 10% slack, use N = 500 (2.71 days; Q1 bound 0.0060). Seeds stay at 8: a ninth seed does not change any
conclusion.

**Seed ranges for N = 700** (disjoint from everything used so far: 0-399, 500-619, 700-709, 800-999, 1,000,000-1,000,319;
`experiments/design.py`):
- Evaluation (P3), non-MPC controllers: 500-599, 800-999 and **2000-2399** (700 days). The MPC stays on 500-519 and the stress
  cell on 500-599.
- Held-out confirmation (P4b): **1,000,000-1,000,699** (700 days). The MPC stays on 1,000,000-1,000,019.
- Held-out Q2: moved from 1,000,300-1,000,319, which the extended range now covers, to **1,001,000-1,001,019**.
- For general N: evaluation extension 2000 to 2000 + N - 301; held-out 1,000,000 to 1,000,000 + N - 1; held-out Q2
  1,001,000-1,001,019 (valid for N <= 1,000).
- No held-out day has been generated (seeds >= 1,000,000 are refused), so moving these ranges is a definition change only.
  `heldout/README.md` and `experiments/design.py` (HELD, HELD_Q2, EVAL) must match.

**Statistician confirmation:** confirmed for N = 700 (or 500) with 8 seeds, and with the honest power statement above. The aim
"Q3 power about 0.80" in DP3 (ii) cannot be met and must be withdrawn in the deviation text, not left standing.
