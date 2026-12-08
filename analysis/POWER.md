# POWER: sample size, precision and analysis design for PROTOCOL.md sections 4-5

Signed: **statistician role (same instance as protocol-architect; independent statistician review pending at charter)**, 2026-12-08.
Code: `analysis/power.py` (run `python3 -I analysis/power.py all` from the repo root; 59 s on this 2-vCPU workspace;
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
  1 - 0.05/6 = 99.17% for the 6-test primary family; Holm-adjusted p-values also reported.
- Margin m = 0.10 (10 percentage points of the unshielded policy's saving). Litre fallback when the saving is not
  significantly positive: m_L = 0.01 x mean LF fuel.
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
- Primary family: Q3 ΔG at 6 (κ, ε) cells (κ in {1.2, 1.0} x ε in {0, 13, 53} kW), Holm at familywise α = 0.05; interval-based
  decisions use 99.17% (Bonferroni) intervals, never less conservative than Holm.
- Q1 and Q2 are zero-tolerance claims: one counterexample refutes; more looks make refutation easier, which is the conservative
  direction, so no correction.
- Everything else (G curves, crossover bracket, MPC classification, in-loop variants, unserved energy, compute time, Q4,
  stress cell) is secondary or exploratory: unadjusted 95% intervals, labelled.

## 5. Risks
- Too few clusters: 8 seeds per cell is a small number of training replicates; percentile bootstraps on 16 units under-cover
  slightly. Mitigation: the seed-level Welch t-interval on the litre contrast is reported beside the bootstrap as a sensitivity
  check; a disagreement in decision is reported, the bootstrap decision stands.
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
518,400 cpu-s; slack 18.7%). 1.98 days if the forecast-free shield uses the validated fast equivalent (V17).

## Sign-off
Sections 4-5 of PROTOCOL.md are consistent with this file as of 2026-12-08: statistician role (same instance as
protocol-architect; independent statistician review pending at charter).
