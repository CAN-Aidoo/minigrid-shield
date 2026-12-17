# Protocol: Certified battery reserve for learned minigrid dispatch (working title)

Status: DRAFT until gate G1 is approved. Pilot runs (development data only) go to `results/pilot/` and are never reported as results. After G1 this file is append-only: changes go in `## Deviations` with a date and reason.
Author (accountable): Clement Aidoo · Project class: note (6-page IEEE L-CSS letter) · Frozen at commit: <filled by gate.py>
Drafted 2026-12-08 by protocol-architect; sections 4-5 reviewed in `analysis/POWER.md`, section "## Independent statistician
review (2026-12-08)": verdict **signed with conditions** (F1-F13); F1-F13 applied in this text on 2026-12-08 (F3, F5 decided as
recommended, see section 9). Lead feasibility sign-off (sections 3, 6, 8): `experiments/FEASIBILITY.md`, verdict "FEASIBLE,
conditional on V1-V15 passing in P2" (experiment-lead role held by the Research Director; no separate theory sign-off)
(experiment-lead and theory-lead). Evidence labels: MEASURED (script in this repo, file named), SOURCED (file named, quote),
ASSUMED (a modelling choice), UNVERIFIED.

## 1. Question and claims
- Research question (verbatim, approved at G0, from `.lab/gates/G0_packet.md` line 19, which is verbatim from `.lab/gates/G0_novelty.md`):

> In a simulated off-grid PV-battery-diesel minigrid whose generator needs d steps to come online and whose net-load forecast error is bounded by ε per step, is a closed-form cumulative-deficit battery reserve R*(d, ε, κ) (a sequent-peak sum over the forecast window, no solver and no rollout, where κ is generator capacity over peak net load) both sufficient and necessary for a learned dispatch policy never to cause a supply shortfall that a generator-on-at-full-power fallback would have prevented, and how much of the policy's fuel saving over a HOMER-style load-following dispatcher does the certificate give back as ε grows, compared with a forecast-free worst-case rollout shield and a robust MPC that use the same bounds; it is refuted if any held-out episode whose errors stay inside ε shows an avoidable shortfall under the shield, if an adversarial error sequence inside ε fails to cause an avoidable shortfall when the reserve is lowered below R* by more than one step's energy, or if the closed-form shield gives back more fuel than the rollout shield beyond a margin pre-registered at G1.

- G0 note (verbatim, `.lab/GATE_LOG.md`): "Original wording confirmed; "offline" means off-grid, not offline RL. Revised question approved. Class: note (6-page IEEE L-CSS letter), upgrade to standard only per G0_novelty.md. Data: synthetic 5-minute PV and load as primary, labelled synthetic. Charter conditions 1-9 in G0_charter.md apply; condition 1 (open Hussain, Bui, Kim 2018 and compare with R*) is done first, before any code. (Typed by the author in chat 2026-12-08; run by the Research Director because the slash command is not installed in this session.)"
- Scope fixed by charter condition 1 (`.lab/gates/G0_addendum_hussain.md`): R* is presented as a straightforward generalisation of the
  Hussain, Bui and Kim 2018 n-interval cut (Eq. 13) and of the textbook sequent-peak rule, not as a new formula. The contributions
  tested here are (i) R* as an O(H) certificate on a learned dispatch policy, (ii) the adversarial necessity test, (iii) the fuel
  give-back curve versus ε against a forecast-free rollout shield and a robust MPC, including the undersized-generator regime.
- **Certificate as tested (pilot finding, see 6.2 V15).** R* caps the per-step deficit at the inverter limit P_inv, so it is an
  energy reserve only. When true net load exceeds P_inv while the generator is still starting, the current shield lets an
  avoidable (power-limited) shortfall through. MEASURED with `python3 -I analysis/power.py shieldcheck`: no case at P_inv = 120 kW,
  but 9 of 20 DEV days at P_inv = 90 kW (max 29.97 kWh). On calibration days the highest true net load is 120.71 kW, which is
  above the default 120 kW limit (MEASURED, `power.py calibrate`). The certificate under test is therefore the pair
  **(R*, commitment condition C)**: C admits an action only if, for every step k before the fallback's generator would be
  available from the next state, ub_k <= P_inv, unless that shortfall is also unavoidable for the fallback commanded now. C is
  closed form and O(d). The paper states the certificate as this pair. If the author rejects this, the alternative is in
  section 9, decision D1.
- **Positive result** (Q1 supported, Q2 supported, Q3 supported): in this synthetic simulation, a learned dispatcher can be
  certified with a closed-form check that is sound and tight inside ε, and forecast information buys a measurable share of the RL
  fuel saving compared with a forecast-free certificate at the same soundness.
- **Negative result**, two kinds: (a) Q1 or Q2 refuted: the closed-form claim is wrong as stated, and the paper becomes a
  correction (which constraint breaks it, with the counterexample). (b) the 5.3 classifier returns "certificate costly" (robust MPC
  under the same bound gives back most of the saving): in this simulated setting the guarantee itself costs the fuel, so RL fuel
  savings reported without a forecast-error-aware certificate overstate what a certified dispatcher keeps.
- **Null result**: R* and the forecast-free shield do not differ in fuel beyond the margin at any cell of the clause-3 family. The value then
  reduces to compute and auditability; the paper says that plainly.
- Validation level for every claim: **simulation only, synthetic data**.

## 2. Questions, hypotheses and outcomes
Definitions used in the table (binding; charter condition 2):
- **Fallback F** (verbatim behaviour of `FALLBACK_ACTION` in `experiments/sim/reserve.py`): generator commanded on at the
  decision step (or kept on), available after its remaining start delay, then run at full power Pg_max = κ x 100 kW; battery
  discharges as needed up to the inverter limit P_inv = 120 kW and down to soc_min; PV uncurtailed; surplus charges the battery.
- **Avoidable shortfall of an episode**: A = max(0, U^C - U^F) in kWh, where U^C is the unserved energy of the controller under
  test and U^F the unserved energy of F run **from the same initial state (t = 0, soc0, generator off) on the same day and the
  same true series**. F supplies the most power at every step, so U^F is the least unserved energy any controller can reach
  (checked by V16). An episode **has an avoidable shortfall** if A > τ_A = 1e-6 kWh (10 x the battery-ledger tolerance of
  1e-7 kWh per day in VALIDATION check 1).
- **Certified episode** (Q1 population; decided from forecasts and parameters only, before any controller runs): the forecast
  errors stay inside ε at every step (|e_k| <= ε, check V26), R*(gen off) <= soc_max at every step of the day, soc0 >= R*_0, and
  C is satisfiable at t = 0. Days outside this set are not dropped: they count in Q3 and Q4 and are listed.
- **Fuel** F (L/day) = fuel burned + (a/η_c) x (soc0 - soc_end), with a/η_c = 0.25/0.95 = 0.26316 L per kWh. A controller that
  ends the day with less stored energy pays for it at the generator's marginal rate. The unadjusted fuel is also reported.
- **Give-back** of shield S at a cell: G_S = (F_S - F_RL) / (F_LF - F_RL), where RL is the unshielded policy and LF the
  load-following rule. G = 0: no saving lost; G = 1: all of it lost; G > 1: worse than LF.
- **One step's energy** E_step = P_inv dt / η_d = 120 x (1/12) / 0.95 = 10.53 kWh (`MinigridParams.step_energy_kwh`).
- **Eligibility diagnostic** (calibration only; it defined the clause-3 family in the earlier draft and now defines alternative
  D3b in section 9): (κ, ε) where, on calibration days and for both d, R* is feasible on >= 50% of days
  and the median R* <= the median forecast-free reserve. MEASURED (`power.py calibrate`): κ 1.2 and 1.0 at ε in {0, 13, 53} kW;
  κ 0.5 at ε in {0, 13} kW. ε = 92 kW is not eligible at any κ.
- **Clause-3 family** (D3, adopted on the G1 charter finding G-1): the confirmatory clause-3 tests are the four cells **κ = 1.2 at
  ε in {0, 13, 53, 92} kW**, pooled over d, with Bonferroni **98.75%** intervals (1 - 0.05/4). Rationale, stated plainly:
  (i) clause 3 of the approved question is not restricted in ε, and ε = 92 kW is the realistic forecast error adopted in D4; it
  is also where the clause is most likely to fire (at κ 1.2 and ε 92 kW, R* is infeasible on 95-99% of calibration days and its
  median, 251-284 kWh, exceeds the forecast-free reserve, 119-161 kWh; MEASURED, `power.py calibrate`), so leaving it out would
  narrow the question exactly where it can fail. (ii) κ = 1.2 is the only level where the forecast-free shield can certify at all
  (feasible at every sampled calibration step), so it is the only level where the comparison is informative. (iii) At κ = 1.0 the
  forecast-free reserve is infeasible at every sampled step, so the forecast-free shield is the always-on fallback and R* wins by
  construction: the κ 1.0 cells are reported **descriptively** (same estimator, 95% intervals) and described as "forecast-free
  certification is impossible at κ = 1.0 in this simulation", never as support for clause 3. (iv) κ = 0.5 stays exploratory (Q4):
  R* sits near capacity there (median daily max R*/soc_max 0.85-0.89 at ε 13 kW) and is infeasible on 17-27% of calibration days
  at ε 13 kW and on 100% at ε >= 53 kW, so a refutation would mix certificate cost with infeasibility. Not adopted (alternatives,
  section 9): the earlier 6-cell family and an 8-cell family.

| ID | Question | Hypothesis or "descriptive" | Competing hypothesis | Primary outcome (unit) | Decision rule | Refuted if |
|---|---|---|---|---|---|---|
| Q1 | Soundness: does any certified episode under an (R*, C)-shielded controller show an avoidable shortfall? | Sound: zero certified episodes with A > τ_A in every cell, for every R*-shielded controller (post-hoc RL, in-loop RL, random policies, robust MPC with the R* safety net), on evaluation and held-out days | Soundness is window-wise only and breaks end to end: rolling-tail effects at κ < 1, ceiling clipping, power-limited steps, discretisation | Count of certified episodes with A > 1e-6 kWh (episodes). Headline precision: exact 95% upper bound per distinct day (n = days with >= 1 certified episode in that stage, and pooled over both stages); per-episode and per-cell-day bounds are descriptive only (pseudo-replicated, F7) | Supported if the count is 0 on evaluation days (P3) and 0 on held-out days (P4b) | Any held-out certified episode, any cell, any shielded controller, has A > 1e-6 kWh (clause 1 of the question). A counterexample on evaluation days is reported at G2 as a refutation too |
| Q2 | Tightness: does lowering the reserve below R* by more than one step's energy let the worst error sequence inside ε cause a shortfall? | Necessary: every testable state breaks | R* is conservative: some states survive below R* - E_step (battery ceiling, inverter cap or efficiency make the sum loose) | Share of testable states where soc = R* - 1.05 E_step does NOT produce extra shortfall (fraction, with exact 95% upper bound) | Supported if the share is 0 at both stages | Any testable state, evaluation or held-out, where the replay from R* - 1.05 E_step under truth = nhat + ε at every step (error mode `worst`) has unserved energy no more than τ_A = 1e-6 kWh above the replay from R* (clause 2) |
| Q3 | Give-back: how much of the policy's fuel saving over LF does the certificate give back as ε grows, versus the forecast-free rollout shield and robust MPC? | Forecast conditioning pays: ΔG = G_R* - G_ff < 0 at every family cell (κ 1.2, ε in {0, 13, 53, 92} kW). Calibration predicts ΔG > 0 at ε = 92 kW (R* infeasible on 95-99% of days), so clause 3 may fire there; this is tested, not avoided | The closed form is no better or worse than the forecast-free shield (ΔG >= 0); or certification erases the learning benefit (5.3 classifier: "certificate costly") | ΔG in percentage points of the unshielded saving, post-hoc shields on the same 16 policies (8 seeds x 2 d), 300 days per stage | Per family cell, Bonferroni 98.75% intervals only (4 tests): supported if the upper bound of ΔG < 0; "within margin" if the upper bound < +10 pp; otherwise inconclusive. Ratio rule only where the 98.75% lower bound of S = F_LF - F_RL is > 0; otherwise the litre rule (5.3). **Q3 overall** (F6): supported if all four family cells are supported at both stages; refuted if the clause-3 rule fires at any of the four cells (held-out confirmatory, evaluation reported at G2); otherwise mixed, reported cell by cell. κ 1.0 cells: descriptive only, never counted toward Q3 overall | At any family cell (κ 1.2, ε in {0, 13, 53, 92} kW): the 98.75% lower bound of ΔG > 0 and the point estimate > +10 pp (clause 3, margin m = 0.10). Where S is not significantly positive (98.75% lower bound of S <= 0, including S < 0), the same rule on the litre contrast ΔF = F_R* - F_ff with margin m_L = 0.01 x mean LF fuel of that (κ, ε) cell |
| Q4 | (Exploratory) Undersized generator κ_u = 0.5: where does the certificate become infeasible and what does it then cost? | Descriptive. G0 expectation: give-back is largest at κ < 1 | Give-back at κ = 0.5 is not larger than at κ = 1.2 | Fraction of steps with R* infeasible (per ε); G_R*, G_MPC; U and A versus F and LF (kWh/day) | Exploratory, no confirmatory decision. Descriptive statement: "largest at κ < 1" holds if G_R*(0.5) > G_R*(1.2) at every ε where both are defined | Not a refutation target; a contradiction is reported as exploratory |

Secondary outcomes (pre-specified, descriptive, 95% intervals unadjusted): G curves for every shield and every cell; crossover
bracket ε* (the adjacent ε pair where ΔG changes sign at κ = 1.2); robust-MPC classification (5.3); shield-in-the-loop variants;
unserved energy U and combined cost F + 5 U (L/day, 5 L/kWh is the reward's value of lost load); generator starts; shield
intervention rate (share of steps with level > 0); C-intervention count (steps where C, not R*, blocked an action) per cell,
controller and error mode (DF4); certify-failure count; per-decision compute time (median and p99, µs).

## 3. System, data and materials
**Software** (MEASURED in this workspace unless noted): Python 3.13.18; numpy 2.5.3; pandas 3.0.5; scipy 1.18.1 (HiGHS via
`scipy.optimize.milp`); pvlib 0.16.1; torch 2.15.0, stable-baselines3 2.9.2, gymnasium 1.4.0 (versions as installed by the pilot,
`experiments/PILOT.md`; not present in the workspace at drafting time, the venv lived in /tmp). pvlib was also absent at the start
of this task and was reinstalled at 0.16.1: the experiment-lead must add `experiments/requirements.txt` with these pins before
scored runs. Simulator at commit 53858cb (SHA-256 at drafting: reserve.py 068d526d..., plant.py a6855d40..., scenario.py
4876c858..., env.py 5d3495bc..., controllers.py a9df0f52..., params.py dbd1d24e..., driver.py bfbc04ec...; full hashes from
`sha256sum experiments/sim/*.py`). reserve.py will change (commitment condition C, forecast-free shield, MPC). Every scored
result carries the commit and file hashes in its manifest (`experiments/provenance.py`), and the scored-run commit is tagged.
**Hardware** (MEASURED, `lscpu`, `free`): cloud workspace, 2 vCPU Intel Xeon @ 2.30 GHz (1 thread per core), 7 GB RAM, Linux
6.18.44, no GPU. BIOS/firmware not exposed. No instruments.
**Plant** (`experiments/sim`, defaults in `params.py`, all ASSUMED magnitudes, synthetic, see `MODEL_CARD.md`): 5-minute step;
load peak 100 kW; PV 200 kWp, PR 0.80, Kumasi coordinate; battery 400 kWh, SoC 20-100%, η_c = η_d = 0.95, P_inv = 120 kW;
generator minimum load 30% of Pg_max, fuel 0.25 L/kWh + 0.08 L/h per kW rated; R* window H = 288 steps (24 h) for every shield;
fixed-vintage forecast nhat = net + e, |e| <= ε, error mode `ar1` unless stated. Only κ, d and ε vary.
**Controllers** (all read only the forecast, never the truth, except that the forecast-free shield reads the last measured net load):
1. LF: `LoadFollowing` in `controllers.py` (HOMER-style adaptation, not HOMER code; margin 0.10, min_run 6; not tuned).
2. F: fallback, always (reference for A and an upper fuel reference).
3. RL: SB3 PPO, MlpPolicy [64, 64], n_steps 2048, batch 256, 5 epochs, lr 3e-4, γ 0.995, GAE 0.95, reward normalisation
   (VecNormalize, norm_obs False), 1 env, 1 torch thread, 1.5M steps, observation and reward as in `env.py` (reward -(fuel +
   5 x unserved) per step, terminal value 0.30 L/kWh). Training days DEV-train, error mode ar1 at the cell's ε, initial SoC
   uniform 0.4-1.0 of capacity. No hyperparameter search. **The policy used is the final checkpoint**; DEV-eval curves are logged
   for convergence only and never used to select a checkpoint.
4. RL + (R*, C) post hoc: the unshielded policy's action passed through the shield (`shield_action` plus C).
5. RL + forecast-free shield post hoc (Nekoei-style bound, no forecast): worst-case net load
   ub^ff_{t+k} = min(N_max, n_{t-1} + (k+1) r_max), k = 0..H-1, with N_max = 120.70828 kW and r_max = 125.63521 kW per step
   (MEASURED on calibration days 300-399, `analysis/design_calibration.json`), same fallback F, same window H = 288, same candidate
   ladder (levels 0-3) as `shield_action`; a candidate is admitted iff the plant rollout of F from its next state under ub^ff has no
   avoidable shortfall and C holds. Difference from Nekoei et al.: their rollout lasts 9 minutes; ours spans H so that both
   shields certify the same property (deviation from their design, stated in the paper). The literal forward rollout is used
   for timing; the closed-form backward recursion on ub^ff may be used for training and evaluation only if V17 passes.
   At κ in {1.0, 0.5} the forecast-free reserve is infeasible at every sampled calibration step (MEASURED), so this controller
   is identical to F there: it is evaluated as F and not trained.
6. RL trained with the shield in the loop (secondary): R* for κ in {1.2, 1.0}; forecast-free for κ = 1.2.
7. Robust MPC: receding horizon 72 steps, re-solved every step, MILP (generator on/off with start delay and minimum load) by
   HiGHS (`scipy.optimize.milp`), time limit 1.0 s, relative gap 1e-3. Constraints under the worst case ub = nhat + ε (the same
   bound as R*): battery dynamics with efficiencies and inverter limit, soc_min <= soc <= soc_max, unserved energy allowed only with
   the reward's 5 L/kWh penalty, terminal soc_72 >= R*(ub[t+72:], rem) (the closed-form tail certifies the rest of the 24-h window).
   Objective: the RL reward over the horizon (fuel + 5 x unserved - 0.30 x terminal stored-energy change). The first action is
   applied after passing the (R*, C) shield (safety net; interventions counted, V19e). At ε = 0 it is the perfect-forecast MPC.
8. Random policy + (R*, C): `RandomController` with seeds 21-25 (Q1 stress only).
Q1 error modes (F7): random policies run `ar1`, `uniform`, `bang` and `worst` on every Q1 day; RL + (R*, C) post hoc runs `ar1` on
all days and additionally `worst` and `bang` on the first 100 days of each stage; robust MPC runs `ar1` on its 100 days and
additionally `worst` and `bang` on the first 20 days of each stage. The extra modes feed Q1 only (Q3 uses `ar1`).
**Data**: all series SYNTHETIC from `make_scenario` (pvlib clear-sky x Markov clear-sky index; diurnal load with noise), labelled
synthetic everywhere (charter condition 9). No external dataset is used. Licences: project code MIT, paper and generated data
CC BY 4.0 (`.lab/gates/G0_packet.md`); pymgrid is not used (hourly cross-check V25 optional); pvlib and numpy licence fields are
empty in the installed metadata (UNVERIFIED; release-manager records them from the projects' licence files).
**Splits and seeds** (scenario seed = day; all sets disjoint; V22 asserts it):

| Set | Scenario seeds | Days | Use |
|---|---|---|---|
| DEV-train | 0-199 | 200 | RL training (pilot used 0-39) |
| DEV-eval | 200-249 | 50 | training curves only, no selection |
| Validation and pilot | 0-99 (validation tests), 0-19 (V15); 250-299 spare | - | instrument checks; overlap with DEV-train allowed (both development) |
| Calibration | 300-399 | 100 | ε anchors (2-day scenarios), N_max and r_max, κ_u, eligibility (1-day scenarios); `analysis/design_calibration.json` |
| Evaluation (P3 scored) | 500-599 and 800-999 | 300 | Q1, Q3, Q4 for the non-MPC controllers (F3); robust MPC and the stress cell use 500-599 only |
| Q2 adversarial (P3) | 600-619 | 20 | Q2 |
| Timing benchmark | 700-709 | 10 | compute time |
| Held-out confirmation (P4b) | 1,000,000-1,000,299 | 300 | Q1, Q3, Q4 confirmation (non-MPC); robust MPC uses 1,000,000-1,000,099 |
| Held-out Q2 (P4b) | 1,000,300-1,000,319 | 20 | Q2 confirmation |

Other seeds: PPO seeds 11-18 (unshielded; 11-15 also for in-loop), reserve 19, 20 (crash replacement only, 5.6); random-policy
seeds 21-25; bootstrap seed 20261208; run-order seed 1208. The held-out set is defined in `heldout/README.md`: the held-out days are
computed only after G2, once, by `make_scenario` at the frozen commit; after G1 only the generator unlock may be written (seeds
>= 1,000,000 are refused until then).

## 4. Design and sample size
**4.1 Factors and levels** (fixed in numbers here; charter condition 2 and the pilot cut, charter condition 4):
- ε (kW, = % of load peak): **{0, 13, 53, 92}**. Calibration rule (fixed before computing): reference forecaster = day-ahead
  persistence of net load; ε_low = ceil(q95 of |error| on zero-PV steps) = 13 (q95 12.63); ε_real = ceil(q95 of |error| on all
  steps) = 92 (q95 91.19); ε_mid = ceil((ε_low + ε_real)/2) = 53. MEASURED on calibration days 300-399 (`power.py calibrate`).
  Justification: 0 = perfect forecast; ε_low = a load-only forecast error (what remains when PV is zero); ε_real = a
  conventional 95% prediction band of a naive day-ahead forecaster; ε_mid brackets the crossover with the forecast-free reserve
  (at κ = 1.2 the median R* is below the forecast-free reserve at 53 kW and above it at 92 kW, MEASURED). The question's
  "forecast-free top" level is replaced by the forecast-free shield itself (an explicit comparator rather than an ε level).
  Coverage of the persistence forecaster on calibration days: 68.5%, 87.1% and 95.1% of steps, but only 0%, 0% and 2% of whole
  days, inside ε_low, ε_mid, ε_real. The guarantee's premise therefore almost never holds for a whole day under a naive forecast;
  this is reported, not hidden.
- d (steps of 5 min): **{2, 6}** = 10 and 30 minutes. 2 is the step count closest to Nekoei et al.'s 9-minute rollout window
  (SOURCED, `.lab/gates/G0_novelty.md` quote N1-d) and 6 is the top of the model-card range. The pilot default d = 3 is dropped
  to afford a third κ level.
- κ: **{1.2, 1.0, 0.5}**. 1.2: generator at about the historical net-load peak (N_max = 120.71 kW vs Pg_max = 120 kW), the regime
  of Nekoei et al.; the forecast-free reserve is feasible at every sampled step (MEASURED). 1.0: "κ near 1"; the forecast-free
  reserve is infeasible at every step while R* is feasible on most days for ε <= 53 (MEASURED). 0.5 = κ_u by the rule fixed
  before computing: the largest κ < 1 in {0.3, ..., 0.9} with median daily maximum of R*/soc_max >= 0.8 at ε_low and d = 6 (the
  reserve takes at least three quarters of the usable band on a typical day) and R* infeasible on <= 10% of calibration days at
  ε = 0 for both d (certified days exist for Q1). MEASURED: 0.89 and 0% at κ = 0.5; κ = 0.6 gives 0.73. Battery stays 400 kWh.
  The rule was written with the pilot diagnostic's coarse values in view (VALIDATION.md design diagnostic; DEV, reserve values
  only, no controller outcome); it uses no fuel or shortfall outcome of any controller.
- Cells: 4 x 2 x 3 = **24**. Controllers per cell: LF, F, RL (8 seeds), RL+R* post hoc (8), RL+ff post hoc (8; identical to F at
  κ <= 1.0), RL+R* in loop (5; κ >= 1.0), RL+ff in loop (5; κ = 1.2), robust MPC, random+R* (5 x 4 error modes, Q1 only).
- **Recorded cut** (charter condition 4): the full grid (6 ε x 4 d x 3 κ x 10 seeds x 3 trained controllers) was projected at
  10-16 days (MEASURED, `experiments/PILOT.md`). Adopted: 24 cells; 8 seeds for the primary (unshielded) policies; in-loop
  training only where it is not degenerate; 1.5M steps (pilot plateau at 1.2M, still rising at 1.5M). Projected total, including
  the forecast-free rollout and the robust MPC, with 100 days per stage: 421,621 cpu-s = 2.44 days wall (1.99 days if V17 allows
  the fast equivalent; `power.py budget`). **Adopted (F3): 300 evaluation and 300 held-out days for the non-MPC controllers, MPC
  and Q2 unchanged: 480,049 cpu-s = 2.78 days wall, slack 7.4% under the 3-day cap** (2.25 days with the fast equivalent;
  `power.py sensitivity`, `budget(eval_days_non_mpc=300)`, MEASURED pilot rates). The extra Q1 error modes (F7) add about
  22,835 cpu-s (14,990 RL post hoc + 7,845 MPC; arithmetic from the same pilot rates, not printed by `power.py`): about 2.91 days
  in total, slack about 3%; the pre-ordered cuts in section 8 protect the cap. Not run: the hourly pymgrid setting, the standard-class upgrade.

**4.2 Discriminating design** (where the hypotheses predict different outcomes, and the cells that sample it; reserve numbers
are MEASURED medians on calibration days, `power.py calibrate`):

| Contrast | Hypothesis predicts | Competing hypothesis predicts | Cells that test it |
|---|---|---|---|
| Forecast-conditioned vs forecast-free certificate, generator near the historical peak | ΔG < 0: R* holds a smaller reserve (median 86-128 kWh vs 119-161 kWh) and burns less fuel | ΔG >= 0: the smaller reserve does not translate into fuel, or R* clips more often | κ 1.2, ε {0, 13, 53}, d {2, 6} (clause-3 family) |
| Same, generator below the historical peak (κ near 1) | ΔG << 0: forecast-free certification is impossible (fallback, generator always on) while R* is feasible on most days | Forecast-free is not costlier than R* | κ 1.0, ε {0, 13, 53} (descriptive only: R* wins by construction, not a clause-3 test) |
| Crossover as ε grows | ΔG rises with ε and turns positive between 53 and 92 kW at κ 1.2 (R* median 251-284 kWh at 92 kW, above the forecast-free reserve) | Flat ΔG: forecasts never matter | κ 1.2, all ε; the ε 92 kW cell is in the clause-3 family, where clause 3 can fire (confirmatory); the bracket ε* is secondary |
| "Certificate costly" vs "policy poor under the certificate" | If the certificate is costly, robust MPC under the same bound also gives back >= 0.5 | If the policy is poor, robust MPC keeps most of the saving (G_MPC < 0.5) while RL+R* does not | every cell; classifier 5.3 |
| Soundness independent of policy quality | A = 0 for any policy, including random and generator-never-on inner policies | A > 0 for some inner policy or error mode | all cells; random+R* x 4 error modes; V15 |
| Tightness independent of policy quality | Every state at R* - 1.05 E_step breaks under the worst sequence | Some states survive (slack) | all cells; 5,760 states per cell per stage |
| Guarantee is conditional on ε (stress, labelled) | With true errors up to 2ε, A > 0 appears | A stays 0 (the bound has slack in practice) | κ 1.0, d 6, ε 13 with true errors in ±26 kW; evaluation days |
| Undersized regime (exploratory) | G_R* largest at κ 0.5; R* infeasible from ε 53 up | G at κ 0.5 not larger | κ 0.5, all ε |

**4.3 Calibration versus evaluation.** Fitted or calibrated quantities, all on calibration days 300-399 only: ε_low, ε_mid,
ε_real, N_max, r_max, κ_u, eligibility diagnostic (7 numbers and one diagnostic map). R* itself has zero fitted parameters. RL policies are
trained on DEV-train only. LF thresholds are fixed constants. Nothing is tuned on evaluation or held-out days.
**4.4 Sample size** (`analysis/POWER.md`): 8 unshielded seeds per cell; 300 evaluation and 300 held-out days for the non-MPC
controllers (robust MPC 100 + 100); 20 + 20 Q2 days. Q3 power to detect ΔG = -10 pp at a family cell, with the 4-test Bonferroni level (98.75%) and the shared-day two-way bootstrap in the worst case (whole paired day variance shared), central planning assumptions: **0.80 at 300 days** (0.51 at 100 days); false refutation 0.003 per cell when ΔG = 0 (familywise <= 0.012), rising to 0.022 per cell if the unshielded saving is only 5% of LF fuel; P(refute | ΔG = +0.20) = 1.00 (MEASURED, `power.py sensitivity`; FLAG-S1 resolved 2026-12-08, statistician countersign in `analysis/POWER.md`). Power to support at ε = 92 kW is not a target: calibration predicts ΔG > 0 there. Q1 headline (F7): exact 95% upper bound per distinct day with zero failures, 0.0099 per stage
(300 days) and 0.0050 pooled over both stages; per-episode and per-cell-day bounds are descriptive only. This supports "no
counterexample in a search of this size", not a reliability estimate; soundness rests on the derivation and the V-checks, and is
called a proof only if a checked proof exists in `theory/` (G1 charter condition 6).
**4.5 Randomisation and blocking.** Outcomes are deterministic given seeds, so run order affects only wall time. Still, all 312
training jobs (192 unshielded, 80 in-loop R*, 40 in-loop forecast-free) are listed in a fixed table. The 192 unshielded (primary)
jobs run first, permuted among themselves with `numpy.random.default_rng(1208).permutation`; the 120 secondary jobs follow,
permuted with the same generator (F10). Jobs are pulled by 2 worker processes (1 torch thread each, no other jobs). Evaluation
jobs run after all training, in an order permuted with the same generator. Days are blocks (every controller sees the same days);
the primary Q3 contrast is paired within policy. Timing benchmarks (compute time) run alone on an idle host, with the three
implementations interleaved in random order (seed 1208), 5 repeats of 10,000 decisions each on days 700-709.

## 5. Analysis plan
5.1 **Q1.** Count of certified episodes with A > 1e-6 kWh, per cell and controller, at each stage; exact one-sided 95% upper bound
1 - 0.05^(1/n) per distinct day as the headline, with n = number of distinct days with >= 1 certified episode in that stage (not
assumed), and pooled over both stages; per episode and per cell-day reported as descriptive only (episodes and cells on one day
share the scenario) (F7). Every counterexample is listed with day, cell, controller, step and the
trace saved. Non-certified episodes are tabulated separately (count, U, A), never used for the Q1 decision.
5.2 **Q2.** States: every 3rd step (96 per day) x generator state {off: rem = d after command; starting: rem = ceil(d/2); on:
rem = 0} x cell x day. Testable: R* feasible (not clipped) and R* - 1.05 E_step >= soc_min. For each testable state, replay F for H
steps under truth = nhat + ε (error mode `worst`) from soc = R* and from soc = R* - δ, δ in {1.05 E_step (decision), 1e-3 kWh (descriptive)}; a state
"breaks" if unserved(R* - δ) > unserved(R*) + τ_A, with τ_A = 1e-6 kWh as for Q1 (F4). Report counts, excluded counts by reason, the exact 95% bound, and the
largest δ that does not break (slack) as a descriptive distribution.
5.3 **Q3.** Primary: ΔG per family cell (κ 1.2, ε in {0, 13, 53, 92} kW), pooled over d (16 policies), as in `analysis/POWER.md` 3: ratio of
means; two-way percentile bootstrap: in each of 10,000 replicates (seed 20261208) the 16 policy indices and the day indices are
drawn independently with replacement, and the same day indices are used for every policy and every controller (numerator and
denominator) (F11); replicates whose denominator is <= 0 are kept with ΔG = +inf (F2). Decisions use Bonferroni 98.75% intervals
(4 tests) only; no Holm step and no p-values decide anything (F1). Sensitivity (reported, not decisive): paired one-sample t-interval
(df = 15) on the per-policy litre contrasts F_R*,i - F_ff,i (F11); a disagreement is reported, the bootstrap decision stands.
Saving switch (F2): S = F_LF - F_RL with its 98.75% interval per cell; the ratio rule applies only if the lower bound of S is > 0.
Otherwise (including S < 0, where ΔG would flip sign) all three decisions use the litre contrast ΔF = F_R* - F_ff with
m_L = 0.01 x mean LF fuel of that (κ, ε) cell (pooled over d, same stage's days): supported if the 98.75% upper bound of ΔF < 0;
within margin if it is < m_L; refuted if the lower bound is > 0 and the point estimate > m_L; otherwise inconclusive. 0.01 x LF
equals 10 pp only when S/LF = 0.10; when S is smaller the litre margin is the more lenient one, and the report says so.
κ 1.0 cells (ε in {0, 13, 53}): the same estimator with 95% intervals, reported descriptively, outside the family. Secondary: G_S per shield per cell (95% intervals); crossover bracket
ε* at κ 1.2 (adjacent ε levels where the ΔG point estimate changes sign; linear interpolation reported as indicative only);
**MPC classifier** at every cell: "certificate cheap" if the 95% upper bound of G_R* < 0.5; "certificate costly" if the 95% lower
bound of G_MPC >= 0.5; "policy poor under the certificate" if the 95% lower bound of G_R* >= 0.5 and the upper bound of G_MPC < 0.5
and the 95% interval of G_R* - G_MPC lies above 0; otherwise "unclassified". (0.5 = "most of the saving", the G0 packet's negative-
result wording: "the guarantee itself costs most of the RL fuel saving".) In-loop variants: same estimators, descriptive, and the
in-loop minus post-hoc difference. U, F + 5U, starts, intervention rate, compute time: means or medians with 95% intervals.
5.4 **Q4** (exploratory): the Q3 estimators at κ 0.5 and at κ 1.0, ε 92 kW; infeasible-step fraction per ε; U and A of
every controller versus F and LF. Labelled exploratory in every table and figure; never in the abstract as a confirmed finding.
5.5 **Stress cell** (labelled "outside the guarantee"): κ 1.0, d 6, shield ε = 13 kW; true errors from `ar1` with bound 26 kW and
from the worst case truth = (shield's ub) + 13 kW; controllers RL+R* post hoc (8 policies of that cell), random+R* (5),
generator-never-on+R*; evaluation days 500-599. Report the count and size of A. Not part of Q1; a positive count is the
expected demonstration that the guarantee is conditional, and a zero count is reported as slack, not as extra soundness.
5.6 **Exclusion, failure and crash rules** (decided now):
- No episode is excluded because of its outcome. Population membership (certified or not) is computed from forecasts and
  parameters before controllers run.
- Training crash (exception, NaN in loss or parameters): rerun once with the same seed; if it fails again, use reserve seed 19,
  then 20; every failure is listed. A policy that trains but performs badly is not a failure and is never replaced.
- If fewer than 6 valid policies remain in either d cell of a (κ, ε), that (κ, ε) is reported as "insufficient" (no decision) (F10).
- **Counterexample versus bug** (F8): a Q1 or Q2 counterexample is a result, not a crash. If a code fault is later found behind it,
  the counterexample is still reported as a refutation of the certificate as frozen at G1; the fixed certificate is reported as a
  dated deviation and cannot be the confirmatory result for that clause.
- Simulation exception during evaluation: rerun once; a repeat (deterministic) means a bug: stop, raise AMBER, fix, record a
  dated deviation, rerun the whole affected controller in all cells.
- MPC timeout (> 1.0 s) or infeasible solve: apply the (R*, C)-shielded fallback action for that step; count reported; if > 5% of
  decisions in a cell, that cell's MPC result is flagged in every table.
- Shield certify failures (level 3 with `fallback_cannot_certify`): counted, not excluded.
- Timing: no outliers removed; median and p99 reported.
5.7 **Two stages.** Every decision rule is applied on evaluation days (P3, reported at G2) and again, unchanged, on held-out days
(P4b, single run after G2, frozen policies, no retraining). A claim enters the abstract only if both stages agree; if they
disagree, the held-out decision is reported as the confirmatory result and the disagreement is stated. The held-out stage reuses
the same 16 policies per (κ, ε): it confirms generalisation over days, not over training seeds, and the two stages are not called
independent replications (F12).
5.8 **Exploratory** (labelled): E1 Nekoei-window forecast-free shield (window d + 1 steps) applied post hoc to the unshielded
policies, Q1 meter only; E2 κ 0.5 in-loop training is NOT run (budget); E3 any analysis not listed above.

## 6. Validation plan
All checks pass before any scored run; results go to `results/validation.json` (allowed after G1) with tolerance and PASS/FAIL.
6.1 Carried over from `experiments/sim/VALIDATION.md` (tolerances verbatim there): V1 energy balance 1e-9 kW per step and battery
ledger 1e-7 kWh per day; V2 start delay exact; V3 determinism bit-identical; V4 held-out seeds refused; V5-V7 analytic reserve
cases 1e-9 kWh; V8 Hussain Eq. (13) special case 1e-6 relative; V9 R* <= Hussain sum when net load changes sign, 1e-9; V10 max-prefix
= recursion when the ceiling is slack, 1e-6 kWh; V11 random sufficiency sweep 1e-7 kWh; V12 adversarial necessity (shortfall
> τ_A = 1e-6 kWh counts as broken; VALIDATION.md used 1e-9 kWh, aligned with the Q2 rule, DF9); V13 shield end to end, zero unserved, 1e-7 kWh; V14 negative control (> 1 kWh unshielded vs exactly 0).
V11-V14 are re-run at every κ in {1.2, 1.0, 0.5} and d in {2, 6} (VALIDATION.md ran them at κ 1.6 and 1.2 only).
6.2 New checks:
- **V15 power-limited commitment** (pilot FAIL, must pass): P_inv = 90 kW, κ 1.2, d 6, ε 13, inner policy never starts the
  generator, (R*, C) shield, DEV days 0-19, modes ar1 and worst: A <= 1e-6 kWh in all 40 episodes. Today, with R* alone:
  9/20 and 9/20 episodes fail, max 29.97 kWh (`python3 -I analysis/power.py shieldcheck`, MEASURED).
- V16 avoidable-shortfall meter: U^F <= U^C + 1e-9 kWh for LF, random, RL-like and never-on controllers on 20 DEV days per κ; and
  three hand-built cases with known A, exact to 1e-9 kWh.
- V17 forecast-free shield: literal forward rollout vs backward recursion on ub^ff give identical levels and actions on 10,000
  random DEV states (0 mismatches) and reserves within 1e-6 kWh. Fail means the literal rollout is used everywhere.
- V18 bound constants: N_max, r_max and the ε levels used by the rig equal `analysis/design_calibration.json` exactly.
- V19 robust MPC: (a) applied plans satisfy worst-case soc >= soc_min - 1e-6 kWh and terminal soc >= R* - 1e-6 kWh; (b) a hand
  case with constant net load and a known optimum matches within 1e-3 L; (c) MILP objective >= LP-relaxation objective - 1e-6 on
  100 DEV solves; (d) timeouts <= 1% of decisions on 5 DEV days per κ; (e) shield safety-net interventions on MPC <= 1% of steps
  on those days (above that the MPC is treated as buggy).
- V20 RL determinism: two 100k-step trainings with the same seed give identical DEV-eval fuel (|difference| <= 1e-9 L) on 5 days.
- V21 LF conformance: three constructed situations (battery ample, battery short with lead, net above P_inv) give exactly the
  documented rule's command.
- V22 seed sets disjoint (script assert over section 3 table); V4 repeated with the scored-run code.
- V23 fuel adjustment: F equals fuel + 0.26316 x (soc0 - soc_end) to 1e-9 L on 10 DEV episodes.
- V24 timing harness: coefficient of variation of the median across 5 repeats < 10%, else rerun on an idle host.
- V26 premise: for every evaluation and held-out cell and error mode inside ε, max |e_k| <= ε + 1e-12 kW; for the stress cell,
  max |e_k| > ε (the errors really are outside).
- V25 (non-blocking, reported only): pymgrid 1.2.2 hourly cross-check, battery SoC trajectories within 1% of capacity on 3 DEV
  days with identical hourly inputs.
Not validated and stated as limitations: timestep convergence (5 vs 2.5/10 min), parameter sensitivity, comparison with any
measured site or with HOMER itself.

## 7. Threats to validity
- **Internal.** (a) The shield as coded misses power-limited shortfall (V15); mitigated by C and V15; if C is not adopted, the
  claim is restricted (D1). (b) Post-hoc shielding of a policy that never saw the shield may overstate give-back; mitigated by the
  in-loop variants (secondary) and stated. (c) RL training noise: 8 seeds, paired contrast, policy as unit. (d) LF is our
  adaptation, not HOMER's code; stated as "HOMER-style". (e) Fuel accounting depends on the terminal-energy adjustment; the
  unadjusted fuel is reported too. (f) Implementation bugs: validation suite and the reproducibility audit at P4.
- **External.** Synthetic PV and load (pvlib clear-sky x Markov index; ASSUMED parameters), one site coordinate, one plant model
  (single bus, no frequency, voltage, ramp limits, minimum run time, cool-down or battery ageing), fixed-vintage forecasts with a
  constant per-step bound, AR(1) error shape, simulation only. Results do not transfer to real minigrids without a site study.
  Paper sentence: "All results are from a synthetic single-bus simulation; no real site, forecast or hardware was used."
- **Construct.** A uses an always-on fallback from the episode start as the reference: it measures "load shed that full
  generation plus battery would have served", not reliability indices (SAIDI and similar). Give-back is a ratio with a noisy
  denominator; litres and the denominator are reported beside it. The constant ε misrepresents PV forecast error (large by day,
  small at night): a naive forecaster covers 95% of steps at ε = 92 kW but only 2% of whole days (MEASURED), so the "inside ε"
  premise is strong. The forecast-free comparator uses Nekoei et al.'s bound but our window, not their 9-minute rollout.
- **Conclusion.** Few training replicates (8 per cell); planning variances ASSUMED; Q3 may be inconclusive if the policy-by-shield
  variance is large (about 0.80 power in the worst shared-day case at 300 days, 0.34 if the policy-by-shield SD is 2% of LF fuel; `analysis/POWER.md` adopted-design note); 4-test Bonferroni family (98.75%), per-cell false refutation 0.003 (0.022 if the saving is small);
evaluation and held-out stages share the same trained policies, so the held-out run confirms over new days only, not over new
training seeds (F12); Q1 and Q2 zero-failure bounds are about the search effort, not a proof (the
  proof is theory-lead's). Q4 and all secondary outcomes are not confirmatory.
- **What we will not be able to claim**: field performance; any fuel number for a real site; that undersized generators are
  common in sub-Saharan minigrids (UNVERIFIED; charter condition 6); that R* is a new formula (charter condition 1 addendum); "no
  power limit" in Nekoei et al. (they have a 600 kW battery power limit and a 5% emergency SoC reserve; say "no separate inverter
  limit", charter condition 6); that Looney et al.'s computed boundary is necessary (it is shown conservative; charter condition 6).

## 8. Stopping rules, budget and safety
- Compute: hard cap 3 days wall (518,400 cpu-s) on this 2-vCPU workspace for all scored work; projected 2.78 days (about 2.91 with the F7 error modes). After the first
  10% of training jobs (31 jobs) the experiment-lead re-projects. If the projection exceeds the cap, cuts apply in this order, each
  as a dated deviation: (1) drop in-loop forecast-free training; (2) drop in-loop R* training at ε = 92; (3) 1.5M -> 1.2M steps for
  secondary (in-loop) jobs not yet started (pilot 95% plateau). The primary design (8 unshielded seeds at 1.5M steps, which run
  first, post-hoc shields, MPC, LF, F) is never cut, so primary cells never mix training lengths (F10), except by the MPC
  contingency below.
- MPC contingency (DF6, ordered and fixed now): re-project the budget as soon as C, the forecast-free shield and the MILP MPC are
  built and V19d timing is measured, before any scored run (not only after 10% of training jobs). If the projection exceeds the
  cap after cuts (1)-(3): cut (4) = robust MPC on the first 50 + 50 days (evaluation 500-549, held-out 1,000,000-1,000,049; the
  classifier and G_MPC stay, intervals widen); cut (5) = drop the extra MPC `worst`/`bang` Q1 modes. Each as a dated deviation;
  the statistician confirms before it applies.
- Money: none (no APC on the planned route; no paid compute). Agent budget: `.lab/BUDGET.md`.
- Crash: section 5.6. Never stop early for good results; never add seeds or days after seeing results.
- Stop and raise RED if: any held-out file is read before G2; a scored result predates the G1 commit; a headline number does not
  reproduce from `make all`.
- Safety: simulation only; no hardware, no electrical work, no human subjects. Dual use: none identified (civilian minigrid
  dispatch). Licences: section 3. AI use: disclosed with the Charter statement (charter condition 5).

## 9. Reporting
- Abstract states: "simulation only" and "synthetic PV and load data" (charter conditions 2 and 9). Every figure and table with
  synthetic series says "synthetic" in its caption. The abstract reports the **Q3 overall decision** (section 2, Q3 row), not a
  chosen cell; any per-cell Q3 sentence lists all four family cells with their decisions; κ 1.0 results are described only as
  "forecast-free certification is impossible at κ = 1.0 in this simulation".
- Every number in the paper comes from `analysis/analyse.py` -> `paper/numbers.tex` (via `analysis/labnum.py`), including the
  design constants (ε levels, N_max, r_max, κ_u), which `analyse.py` reads from `analysis/design_calibration.json`. Planned macros:
  Q1 counts and bounds per stage; Q2 counts, excluded counts and bounds; ΔG, G_R*, G_ff, G_MPC with intervals per cell; S per cell;
  ε* bracket; MPC class per cell; U and F + 5U per controller; compute time medians and p99; stress-cell counts; budget used.
- Figures (IEEE two-column, Q-format): teaser (one synthetic day: SoC, R*, forecast-free reserve, generator); Q2 (shortfall versus
  δ / E_step); Q3 (G versus ε, panels κ 1.2 / 1.0 / 0.5, lines R*, forecast-free, MPC, with intervals); compute-time table.
- Claim templates (fill only the bracketed numbers from numbers.tex; choose the line by the pre-registered decision):
  - Q1 supported: "In synthetic simulation, inside ε, no certified episode showed an avoidable shortfall ([n] episodes over [m]
    simulated days; 95% upper bound [b] per day), on evaluation and held-out days." Refuted: "In synthetic simulation, the
    certificate is not sufficient: [counterexample]."
  - Q2 supported: "In synthetic simulation, lowering the reserve by more than one step's energy below R* always allowed a
    shortfall under an error sequence inside ε ([n] simulated states)." Refuted: "In synthetic simulation, R* is conservative by
    up to [slack] kWh in [k] of [n] states."
  - Q3 overall (abstract): "In synthetic simulation, Q3 was [supported / refuted / mixed] across the four κ = 1.2 cells
    (ε = 0, 13, 53, 92 kW): [cell decisions]." Per cell, supported: "In synthetic simulation at ε = [ε] and κ = 1.2, the
    closed-form certificate gave back [G_R*] of the learned policy's simulated fuel saving versus [G_ff] for the forecast-free
    shield (difference [ΔG], 98.75% CI [lo, hi])." Refuted (clause 3): "In synthetic simulation at ε = [ε], the closed-form
    certificate gave back more simulated fuel than the forecast-free shield, by [ΔG] (> 10 pp)." Inconclusive: "In synthetic
    simulation we could not distinguish the two certificates' give-back at [cells] (98.75% CI [lo, hi])."
  - MPC class: "certificate costly" -> "In this synthetic simulation, even a robust MPC under the same bound gives back [G_MPC]:
    the guarantee, not the policy, costs the simulated fuel." "policy poor" -> "In this synthetic simulation, robust MPC keeps most
    of the saving under the same certificate; the learned policy does not."
  - Q4: always prefixed "In an exploratory analysis, ...".
- Forbidden phrasings: "guarantees zero unserved energy" (only avoidable shortfall inside ε is certified); "real-world"; "first
  shield for minigrid RL"; any fuel saving without the words "simulated" and "synthetic"; "deployable savings"; "no power limit"
  for Nekoei et al. (say "no separate inverter limit"); any statement that Looney et al.'s computed boundary is necessary or
  tight; "undersized generators are common" unless SOURCED; "new reserve formula" or any equivalent; "proved", "provably" or
  "guaranteed" for (R*, C) unless a written proof is in `theory/` and checked before G3 (G1 charter condition 6); presenting
  κ 1.0 results as support for clause 3.
- **Decisions for the author** (F9). Each is written into the text above with the recommended option; the author confirms or
  flips it at G1, and the frozen text must contain no open alternative:
  - **D1 certificate**: adopted (R*, C), the two-part certificate (sections 1 and 6, V15). Alternative: R* alone, claim restricted
    to energy shortfall, power-limited shortfall reported separately.
  - **D2 clause-3 margin**: adopted m = 0.10 (10 pp of the unshielded saving; litre form 0.01 x mean LF fuel). Justified by
    precision and by "a tenth of the saving is the smallest difference that would change an operator's choice between two
    certificates"; no published anchor found.
  - **D3 where clause 3 is tested**: adopted the 4-cell family κ = 1.2 at ε in {0, 13, 53, 92} kW (Bonferroni 98.75%), which
    includes the realistic ε = 92 kW where the clause is most likely to fire; κ 1.0 reported descriptively (passes by
    construction: forecast-free certification is impossible there); κ 0.5 exploratory (Q4). Alternatives, not adopted:
    (b) the earlier 6-cell family κ in {1.2, 1.0} x ε in {0, 13, 53} (99.17%), which omits ε = 92 kW and counts κ 1.0 cells
    that pass by construction; (c) an 8-cell family adding κ 0.5 at ε {0, 13} to (b) (99.375%).
  - **D4 realistic-ε reference**: adopted day-ahead persistence of net load (q95, all steps: 92 kW). Alternative: a better
    reference forecaster (none exists in the simulator today).
  - **D5 day count (F3)**: adopted 300 evaluation and 300 held-out days for the non-MPC controllers (robust MPC 100 + 100; Q2
    20 + 20); 2.78 days wall (about 2.91 with the F7 error modes), cuts pre-ordered. Alternative: keep 100 days and state Q3 power
    as "0.47-0.9 depending on the shared day variance" in 4.4 and section 7.

## Deviations
<!-- YYYY-MM-DD: what changed, why, which results it affects. Append only. -->
- 2026-12-08 (DP1(a) + DP2, approved by the author in chat, verbatim: "Approve deviation DP1(a) + DP2: MPC uses the incumbent at the 1.0 s limit (fallback only without incumbent), MIP gap logged and reported, MPC-class conclusions only where the gap is small; V19d counts no-incumbent decisions; V19e restricted to kappa >= 1.0 with kappa 0.5 interventions reported (Q4 exploratory); apply pre-registered cuts (1)-(5), statistician to confirm."). Why: P2 validation measured MILP timeouts on 31.5-80.6% of decisions at the frozen 1.0 s / 1e-3 settings (V19d, V19e FAIL; experiments/PLAN.md section 5, results/validation.json), and MPC cost 0.35-0.85 s/decision put the plan at 5.49 days against the 3-day cap. Changes: (i) section 3.7/5.6: when the 1.0 s limit is reached with a feasible incumbent, the MPC applies the first action of the incumbent; the shielded fallback is applied only when no incumbent exists; the final relative MIP gap is logged per decision and reported (median, p90) per cell. (ii) V19d counts decisions without an incumbent (tolerance unchanged, <= 1%); limit hits are reported separately. (iii) V19e is evaluated at kappa >= 1.0 only; kappa 0.5 MPC interventions are reported in Q4 (exploratory). (iv) "Gap is small" is fixed now, before any scored run, by the Research Director: a cell's MPC-class reading (classifier 5.3) is reported only if the median logged MIP gap in that cell is <= 5% and its p90 <= 10%; otherwise the classifier reads "MPC inconclusive (gap)" for that cell. (v) Pre-registered cuts (1)-(5) of section 8 apply: (1) no in-loop forecast-free training; (2) no in-loop R* training at eps = 92; (3) 1.2M steps for secondary in-loop jobs; (4) robust MPC on evaluation days 500-549 and held-out 1,000,000-1,000,049; (5) no extra MPC worst/bang Q1 modes. Projected wall 2.59 days. Results affected: Q3 MPC comparator and classifier (weaker benchmark, intervals wider); secondary in-loop rows. Primary design unchanged. Statistician confirmation: pending (cuts apply only after it).
- 2026-12-08 (statistician confirmation of the DP1(a) + DP2 deviation above; cuts (1)-(5) confirmed and in force; wording W1-W3 added by the Research Director as required by the confirmation, analysis/POWER.md "Deviation confirmation"). W1: the reading "certificate costly" requires, in addition, that the median logged relative MIP gap over all MPC decisions of that cell and stage is <= 5% and its p90 <= 10%; otherwise that reading is replaced by "MPC inconclusive (gap)". "Certificate cheap" and "policy poor" are not gated (MPC suboptimality can only raise G_MPC). Decisions that end before the limit count with their final gap. W2: the absolute gap (L, objective units) is logged and reported (median, p90 per cell) beside the relative gap. The development probe (results/pilot/mpc_incumbent_probe.json) showed median relative gaps at the limit of 36% (kappa 1.2) and 15% (kappa 1.0), so "certificate costly" is expected to be unreadable at kappa >= 1.0; this was known before any scored run. W3: with cut (4), every classifier quantity (G_R*, G_MPC, G_R* - G_MPC) is computed on the common MPC days (500-549; held-out 1,000,000-1,000,049), paired by day, with 95% two-way bootstrap intervals. G_R* on all 300 days is reported separately as in Q3. Planned 95% half-width of G_MPC at 50 days: 0.15-0.46.
- 2026-12-08 (DP3, approved by the author in chat, verbatim: "approve: MPC exploratory, re-size days for Q3"). Why: under DP1(a) the robust MPC hits its time limit on about 92% of decisions at kappa >= 1.0 (median relative gap 21% and 9%), the W1 gap rule is met at no kappa so the "certificate costly" reading is unreadable, V19e fails (shield edits 1.94%/2.57% of MPC actions), and MPC uses 260k of 477k cpu-s; meanwhile condition C raised the paired day SD so Q3 power at 300 days is 0.06-0.29 (AMBER N1). Changes: (i) robust MPC becomes EXPLORATORY: run on 20 evaluation days (500-519) and 20 held-out days (1,000,000-1,000,019), reported descriptively with limit-hit rate and gaps, labelled "time-limited MILP"; classifier 5.3 and V19e become reported, not tested; no MPC quantity enters a confirmatory decision. (ii) The freed compute buys evaluation and held-out days for the non-MPC controllers. The day count is fixed BEFORE any scored run from a development-only measurement of the shared share of paired day variance (pilot policies on development days, never evaluation or held-out seeds), sized for Q3 power about 0.80 at the 4-test 98.75% level within the 3-day cap, and entered as a dated deviation confirmed by the statistician. Q3 decision rules, margin and family are unchanged.
- 2026-12-08 (DP3 sizing, approved by the author in chat, verbatim: "Approve DP3 sizing: N = 700 per stage, 8 seeds, Q3 power aim withdrawn (Q3 expected inconclusive, MDD reported); add the paired t-interval guard to clause 3; add pre-registered descriptive Q5: policy-to-policy variation in certificate fuel cost. Then launch scored runs."; statistician confirmation in analysis/POWER.md "DP3 sizing"). The development-only variance measurement (results/pilot/q3_variance, PILOT, dev days 210-309, PPO seeds 11-15, kappa 1.2, d 6) shows that the Q3 contrast F_R*C - F_ff is dominated by policy-by-shield variance (SD 76.0 L/day at eps 13, 51.1 at eps 92; day SD 21.1 and 95.0), so additional days do not raise Q3 power: at the 4-test 98.75% level with 8 seeds, P(support | dG = -0.10) is 0.01-0.07 at every N within the cap, and the minimum detectable litre difference at power 0.80 is about 64 L/day (eps 0-53) and 44 L/day (eps 92). The DP3 (ii) aim "Q3 power about 0.80" is withdrawn; Q3 is expected to read "inconclusive" unless the give-back difference is that large, and the paper says so and reports the minimum detectable difference. The day count is set to N = 700 per stage for the non-MPC controllers, for Q1 precision (per-day bound 0.0043 per stage, 0.0021 pooled) and the day-dominated secondary quantities: evaluation scenario seeds 500-599, 800-999 and 2000-2399; held-out 1,000,000-1,000,699; held-out Q2 moved to 1,001,000-1,001,019; robust MPC stays on 500-519 and 1,000,000-1,000,019, the stress cell on 500-599. Seeds stay at 8. Projected 2.83 days wall. Q3 decision rules, margin and family unchanged, with one addition (guard): clause 3 fires only if, in addition, the paired one-sample t-interval at 98.75% (df = n_units - 1) on the per-policy litre contrast F_R*C,i - F_ff,i lies above 0 (the percentile bootstrap under-covers here: false refutation 0.02-0.03 per cell against a nominal 0.006). New pre-registered DESCRIPTIVE question Q5 (no decision rule, no refutation): policy-to-policy variation in certificate fuel cost. Estimand per family cell (kappa 1.2, eps {0, 13, 53, 92}) and per d: the between-policy SD of the per-policy mean daily litre contrasts (a) F_R*C - F_unshielded and (b) F_R*C - F_ff, from a two-way policy x day random-effects decomposition (method-of-moments ANOVA on the evaluation days; one observation per policy-day), with 95% intervals by bootstrap over policies (resampling the 8 policies) and over days; reported beside the day SD and as a share of mean LF fuel. Held-out days repeat it once. Labelled descriptive in the paper; any statement about why policies differ is exploratory.
- 2026-12-17 (analysis corrections made AFTER the P3 evaluation results were visible; disclosed here per the G2 audit finding m5; Research Director, statistician-implemented; no confirmatory decision rule changed, the Q1/Q3 decision code is unchanged since the blind commit d7ba01d). (i) Q2: the `worst`-mode replay sets nhat = net - eps, so ub = net and the replay does not depend on eps; the four eps cells of each (kappa, d) were byte-identical copies. Q2 is now counted over distinct states (9,508 over 6 (kappa, d) settings, not 38,032; copies merged only when verified identical). Decision unchanged (0 survivors); Q2 is not presented as tested across eps. (ii) The exploratory MPC classifier now reads "undefined (saving not positive)" where G is undefined (it had labelled such cells from infinite bootstrap replicates). (iii) Added descriptive outputs that change no decision: a fuel-and-unserved-energy-versus-eps table and figure (the frozen litre rule decided Q3 because the unshielded saving S <= 0 in every cell, so the planned G figure is empty), and chi-square sensitivity columns for the Q5 between-policy SD (the pre-registered percentile bootstrap of an SD from 8 policies is biased low). (iv) Robust-MPC limit-hit and gap statistics depend on host speed (1.0 s wall-clock limit); they are reported as host-dependent (G2 audit m3).
