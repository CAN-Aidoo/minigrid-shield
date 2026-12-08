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
