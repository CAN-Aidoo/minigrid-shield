# Model card: single-bus off-grid minigrid simulator (DEVELOPMENT, pre-G1)

Status: development instrument. Nothing produced with it is a scored result. All series are SYNTHETIC; all parameter values are
ASSUMED typical small-minigrid magnitudes (UNVERIFIED: no datasheet or site measurement was opened). Sim-to-real gap: not
estimated; the simulator has not been compared with any real site or with pymgrid (the cross-check named in the G0 packet is open).

## Why this simulator
Pure numpy, one AC bus, 5-minute steps, deterministic given a seed. It is the simplest model in which the mechanism under test
exists: a generator that needs d steps to come online, a battery with efficiencies, a ceiling/floor and an inverter limit, and a
net-load forecast with bounded error. Frequency, voltage, power-flow, battery ageing and generator thermal behaviour are excluded.

## Included physics (files: plant.py, scenario.py, reserve.py, env.py)
- Bus balance, exact every step: `pv + g + p_dis = load - unserved + p_chg + dump`. The battery inverter balances the bus.
- Battery: `soc += (eta_c p_chg - p_dis/eta_d) dt`; `soc_min <= soc <= soc_max`; `|p| <= p_inv`; a controller discharge allowance
  `bcap` in [0,1] can ration the battery (creates unserved energy; this is what an unshielded policy can do wrong).
- Generator: command on at t -> available from step t+d; output in [pg_min, pg_max] once available; command off stops it at once.
  Fuel `(a P + b) dt` while commanded on (no-load burn during warm-up is counted).
- PV: pvlib Ineichen clear-sky GHI at Kumasi (6.69 N, -1.62 E, 250 m, UTC+0) x 3-state Markov clear-sky index (AR(1) within-state
  noise) x pv_kwp x PR; GHI used as plane-of-array proxy.
- Load: diurnal shape (morning bump, midday plateau, evening peak 19:30) x day scale (5% lognormal) x AR(1) multiplicative noise.
- Forecast: `nhat_k = net_k + e_k`, one value per target step (fixed vintage, so bounds are time-consistent), `|e_k| <= eps`
  by construction. Modes: ar1 (default), uniform, bang (+-eps), worst (truth = nhat + eps), none.

## Excluded / known artefacts
- No generator minimum run time, cool-down, ramp rate or start-up cost beyond no-load fuel (N1 models these; we do not).
- Fixed-vintage forecast: real forecasts are re-issued; the paper must say so.
- PV curtailment is implicit (surplus beyond what the battery can absorb is dumped).
- R* assumes the worst case is nhat + eps at every step (monotone balance) and credits surplus charging at eta_c; it ignores
  generator minimum load because the fallback runs at full power. A policy that keeps the generator at minimum load is outside the claim.
- Undersized regime: when R* exceeds usable capacity it is clipped to soc_max and flagged infeasible; the guarantee is then only
  "no worse than the fallback from a full battery", not "no shortfall".
- Seeds >= 1_000_000 are refused by `make_scenario` (reserved for heldout/, closed until G2). DEV seeds are 0..999.

## Parameters (defaults in params.py; all ASSUMED; ranges for sensitivity)
| Parameter | Default | Unit | Range for sensitivity |
|---|---|---|---|
| step | 5 | min | 2.5-10 (convergence study OPEN) |
| load peak (= nominal peak net load) | 100 | kW | 50-200 |
| PV | 200 kWp, PR 0.80 | kW | 100-300 |
| battery energy | 400 | kWh | 150-600 |
| SoC window | 20-100 | % | 10-100 |
| eta_c = eta_d | 0.95 | - | 0.85-0.98 |
| inverter limit | 120 | kW | 60-160 |
| kappa = Pg_max / peak net load | 1.2 | - | 0.2-1.6 |
| generator minimum load | 30 | % of Pg_max | 20-40 |
| start delay d | 3 | steps (15 min) | 0-6 steps (0-30 min) |
| fuel | 0.25 L/kWh + 0.08 L/h per kW rated | - | 0.2-0.3; 0.05-0.12 |
| eps | 10 | % of load peak | 0-30 |
| reserve window H | 288 | steps (24 h) | 36-288 |

## Interface
`simulate(params, controller, seed, n_days=1, error_mode="ar1", soc0=None, traces=False) -> dict`;
`MinigridEnv(params, seeds, shield=False)` with gymnasium API (reset/step, Box(-1,1,(3,)) actions, 11-dim observation).
`reserve_required(p, ub, rem, H)` is R* (exact backward recursion); `reserve_prefix` is the saturation-free max-prefix form;
`shield_action(...)` is the clip-or-fallback shield.
