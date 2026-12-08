# Validation of the minigrid simulator, R*, the commitment condition C, the shields and the MPC (INSTRUMENT CHECKS, development; not scored results)

P2 update 2026-12-08. Record of the PROTOCOL section 6 checks: `results/validation.json` (PASS/FAIL, measured value, tolerance per check, manifest with commit and file hashes);
code `experiments/validation_checks.py`, runner `experiments/validate.py`, pytest wrapper `experiments/sim/tests/test_validation.py` (57 tests pass in 153 s: the 40 earlier tests plus 17 V-check wrappers).
Seeds: DEV days 0-99 (V20 uses 200-204 for DEV-eval fuel); never 500-599, 800-999, 600-619, 700-709 or >= 1,000,000.

| ID | Check | Measured | Tolerance | Status |
|---|---|---|---|---|
| V1 | energy balance, battery ledger | 2.8e-14 kW per step; 5.4e-13 kWh per day | 1e-9; 1e-7 | PASS |
| V2 | start delay | [0,0,0,100,100,100] kW | exact | PASS |
| V3 | determinism | bit-identical | bit-identical | PASS |
| V4 | held-out seeds refused (scenario and env) | both raise | raises | PASS |
| V5-V7 | analytic reserve cases | 2.3e-13, 5.7e-14, 0 kWh | 1e-9 | PASS |
| V8 | Hussain Eq. (13) special case, 20 instances | 2.9e-16 relative | 1e-6 | PASS |
| V9 | R* <= Hussain sum when net load changes sign | -27.8 kWh (below) | <= 1e-9 | PASS |
| V10 | max-prefix = recursion, ceiling slack, 200 cases | 2.3e-9 kWh | 1e-6 | PASS |
| V11 | sufficiency sweep, all kappa and d, 691 states | 0 kWh avoidable | 1e-7 | PASS |
| V12 | necessity, all kappa and d | ok at R* 507/507; broken at R* - 1.05 E_step 391/391; at R* - 1e-3 kWh 507/507 | broken if > 1e-6 kWh | PASS |
| V13 | end to end, random policy, 3 modes, eps 13 and 53, all kappa and d, 216 episodes (187 certified) | max A 0 on certified (and on uncertified) | 1e-7 | PASS |
| V14 | negative control | unshielded > 1 kWh in 18/18; shielded A 0 | > 1 kWh vs <= 1e-7 | PASS |
| V15 | (R*, C), never-on inner policy, kappa 1.2, d 6, eps 13, days 0-19, ar1 and worst, P_inv 90 and 120 | max A 0 in all 80 episodes; the same runs without C: 9/20 fail at P_inv 90 in both modes, max 29.97 kWh; C intervened 64 times (ar1, 90 kW) | <= 1e-6 kWh | PASS |
| V16 | U^F <= U^C on 300 episodes (5 controllers x 20 days x 3 kappa); 3 hand cases | min margin 0; hand errors 4.5e-13, 1.3e-12, 0 kWh | 1e-9 | PASS |
| V17 | forecast-free literal rollout vs backward recursion, kappa 1.2, 10,000 states | 0 action/level mismatches; max reserve difference 1.0e-9 kWh over 1,500 states | 0; 1e-6 | PASS (fast form allowed) |
| V18 | N_max, r_max, eps levels vs `design_calibration.json` and PROTOCOL text | equal | exact | PASS |
| V19a | MPC plans: worst-case soc and terminal reserve, 100 plans | 1.4e-14 kWh | 1e-6 | PASS |
| V19b | MPC hand case (unusable battery, constant 50 kW; optimum 20.5 L) | error below 1e-3 L (solved at gap 1e-9) | 1e-3 L | PASS |
| V19c | MILP >= LP relaxation, 100 solves | 1.0e-11 | -1e-6 | PASS |
| V19d | MPC decisions with no incumbent (DP1(a): incumbent applied at the 1.0 s limit), 5 DEV days per kappa, eps 53, d 6, 1,440 decisions each | 0 / 0 / 0 (kappa 1.2 / 1.0 / 0.5) | <= 1% | PASS |
| V19e | MPC safety-net interventions, kappa >= 1.0 only (kappa 0.5 reported, not tested) | 1.94%, 2.57% (kappa 1.2, 1.0); kappa 0.5: 57.4% reported | <= 1% | **FAIL** (open; needs Director/author decision) |
| V20 | RL determinism, two 100k-step trainings | max difference 0 L over 5 days | 1e-9 L | PASS |
| V21 | LF conformance, 3 situations | 0 mismatches | exact | PASS |
| V22 | seed sets disjoint | no overlaps; sizes 200/50/50/100/100/200/20/10/300/20 | disjoint | PASS |
| V23 | fuel adjustment, 10 episodes | 0 L; constant matches 0.26316 to 2.1e-6 | 1e-9 L | PASS |
| V24 | timing harness CV (5 repeats of 10,000 decisions, DEV days 0-9) | (R*, C) 41 us median, forecast-free fast 68 us, literal 1,119 us; CV 0.4-1.0% | < 10% | PASS on idle host (one run with other work on the host gave CV 13-15% and FAILED; rerun idle passed twice) |
| V25 | pymgrid hourly cross-check | not run | non-blocking | NOT_RUN |
| V26 | premise: errors inside eps; stress outside | max excess <= 0 for all eps and modes; stress max error > 13 kW and truth = ub + 13 kW | 1e-12 kW | PASS |

Notes.
- C and R* together (V15) close the power-limited gap of the pilot (R* alone: 9/20 episodes, max 29.97 kWh at P_inv 90 kW). The text of C at PROTOCOL lines 26-28 was implemented unchanged (`commitment_ok`).
- Necessity is exact in this plant (V12): every state below R* by even 1e-3 kWh breaks, because the fallback recursion is exact; the earlier remark about minimum generator load applies only to a fallback that runs at minimum load.
- Soundness is window-wise (rolling window H = 288); end-to-end checks V13 passed at kappa 1.2, 1.0 and 0.5 on certified episodes.
- MPC under DP1(a) (reported, not tested): limit-hit rate 91.8% / 92.2% / 31.7% (kappa 1.2 / 1.0 / 0.5); relative MIP gap median / p90 = 0.214 / 0.837, 0.087 / 0.879, 0.0 / 0.268; the gap-small rule (median <= 5% and p90 <= 10%) is NOT met at any kappa, so a "certificate costly" reading from the MPC comparison is gated off (statistician W1). Mean solve 0.95 / 0.95 / 0.35 s per decision. Absolute gap in L was logged in a 1-day check per kappa (results/pilot/v19de_abslog/); the 5-day records carry relative gaps only.
- V19e FAIL: the shield edits 1.9% / 2.6% of MPC decisions at kappa >= 1.0. Per PROTOCOL V19e the MPC is then treated as buggy. Unverified cause: time-limited incumbents with large gaps propose actions that violate C or R*, which the shield replaces. Not worked around; awaiting a decision.
- Scored driver (experiments/scored.py, experiments/jobs.py): dry-run on a 15-job plan; a rerun skipped 14 finished jobs and a deleted .done marker re-ran only that job. Job outputs are written atomically with a SHA-256 .done marker written last.
- V24 is host-sensitive; the scored timing benchmark must run alone on an idle host (PROTOCOL 4.5).
- Not validated (limitations): timestep convergence, parameter sensitivity, comparison with measured data or HOMER; V25.

---- Earlier record (pre-G1, kept) ----

# Validation of the minigrid simulator, R* and the shield (INSTRUMENT CHECKS, development, pre-G1; not scored results)

Run: `python3 -I -m pytest experiments/sim/tests -q` from the repo root. MEASURED: 40 passed in about 4 s (this workspace, 2 vCPU).
Seeds used are DEV seeds (0-99); `make_scenario` refuses seeds >= 1_000_000 (held-out namespace). `results/validation_sim.json`
is NOT written (results/ is blocked before G1); the pytest run is the record until G1 allows the JSON.

| # | Check (test name in tests/test_sim.py) | Tolerance | Result |
|---|---|---|---|
| 1 | Energy balance closes every step, random params/actions, 6 seeds x 288 steps (`test_energy_balance_every_step`) | 1e-9 kW per step; battery ledger 1e-7 kWh per day; SoC, inverter and non-negativity bounds | PASS |
| 2 | Generator start delay: command at t=0, d=3, output first non-zero at step 3 (`test_generator_start_delay_timing`) | exact | PASS |
| 3 | Determinism: same seed, same controller -> bit-identical traces and totals (`test_determinism_bit_identical`) | exact (`array_equal`) | PASS |
| 4 | Held-out seeds refused (`test_heldout_seeds_refused`) | n/a | PASS |
| 5 | Analytic, constant net load, no generator: R* = soc_min + (n0+eps) H dt / eta_d, hand value 200 + 50*2/0.9 kWh in the test (`test_analytic_constant_net_no_generator`) | 1e-9 kWh | PASS |
| 6 | Analytic, constant net load, generator after delay d=4: peak cumulative deficit at j=d, R* = soc_min + (n0+eps) d dt / eta_d; rem=2 lower; rem=0 and big generator gives the floor (`test_analytic_constant_net_with_generator_after_delay`) | 1e-9 kWh | PASS |
| 7 | Inverter limit enters: draw capped at 30 kW while net load is 50 kW (`test_inverter_limit_enters`) | 1e-9 kWh | PASS |
| 8 | Hussain, Bui, Kim 2018 Eq. (13) special case: kappa=0, eps=0, d=n=H, unit efficiency, no power limit, NL >= 0: R* equals soc_min + dt * sum NL, 20 random instances, n in 3..39 (`test_hussain_eq13_special_case`) | 1e-6 relative | PASS |
| 9 | When net load changes sign, R* <= the Hussain sum (surplus is credited) (`test_rstar_not_above_hussain_when_net_load_changes_sign`) | 1e-9 | PASS |
| 10 | Max-prefix closed form equals the exact backward recursion when the battery ceiling is slack, 200 random cases (`test_prefix_equals_recursion_when_ceiling_slack`) | 1e-6 kWh | PASS |
| 11 | Random sweep, sufficiency: from random states with soc >= R*, fallback replay under errors drawn inside eps has zero avoidable shortfall (excess over the inverter-limit shortfall); 400 draws, >150 feasible (`test_random_sweep_sufficiency`) | 1e-7 kWh | PASS |
| 12 | Adversarial, necessity: with truth = nhat + eps everywhere, fallback from soc = R* never shortfalls (191/191); from soc = R* minus 1.05 x one step's energy it always does (115/115); from R* minus 1e-3 kWh it also does (191/191) (`test_adversarial_below_rstar_breaks`) | shortfall > 1e-9 kWh counts as broken | PASS |
| 13 | End to end: shield + random policy, kappa=1.6, d=3, eps=10%, three error modes (ar1, bang, worst), 6 DEV days each: R* invariant never violated, zero unserved energy (`test_shield_end_to_end_random_policy`) | 1e-7 kWh | PASS |
| 14 | Negative control: the same random policy without the shield loses energy, with the shield loses none (`test_negative_control_unshielded_random_policy_has_shortfalls`) | > 1 kWh vs exactly 0 | PASS |

Observations from the checks (instrument behaviour, not findings):
- Necessity is exact here, not just within one step's energy: any reduction below R* breaks the fallback when the battery ceiling
  and inverter limit do not bind, because the cumulative-deficit recursion is exact for the fallback dynamics. The expected
  failure point named in G0 (minimum generator load and charge efficiency breaking the monotone sum) does not arise because the
  fallback runs the generator at full power and charge efficiency is inside the recursion. It may reappear for a fallback that
  uses minimum-load operation, or with a non-monotone plant (ramp limits, minimum run time), which this model excludes.
- Soundness is window-wise: the claim holds for the H-step window starting at each step. Rolling the window forward adds a new tail
  step; at kappa >= 1.2 the generator covers the tail so the invariant held end to end (check 13 at kappa 1.6). At kappa < 1 the
  extended-tail question and the clipped (infeasible, R* > usable capacity) regime are NOT validated end to end beyond a quick
  8-day-per-kappa smoke run in which shielded and fallback-only runs both had zero unserved energy (not a check in the suite).
- Design diagnostic (seed 3, not a result): with the default 400 kWh battery, R* reaches the usable capacity (infeasible regime)
  only for kappa <= 0.4 at eps >= 10%; it is 12% to 66% of usable capacity at kappa = 0.8. The kappa < 1 cell therefore needs
  kappa about 0.4-0.8 or a smaller battery for the undersized regime to bind. Choose levels at G1 with this in mind.

NOT done (listed so nobody assumes they were): timestep convergence study (5 min vs 2.5/10 min); sensitivity sweep over the
parameter ranges in MODEL_CARD.md; comparison with published or measured data and with pymgrid on the hourly setting; checks of
the HOMER-style baseline against HOMER; checks at the one-step-ahead re-issued-forecast setting (forecast vintage is fixed here).
