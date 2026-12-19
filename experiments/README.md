# experiments/

How the scored results in `results/` were produced. Start with `sim/` (the model), then `design.py` (what was run), then
`scored.py` (how it was run).

| File | What it does |
|---|---|
| `sim/params.py` | every physical constant of the plant (battery, inverter, generator, fuel curve, step length) |
| `sim/scenario.py` | synthetic PV (pvlib clear-sky x Markov clear-sky index), synthetic village load, forecast-error modes |
| `sim/plant.py` | one 5-minute step of battery, inverter and generator physics |
| `sim/reserve.py` | `rstar` (the reserve R*), `commitment_ok` (condition C) and the shields (`shield_action`, forecast-free shield) |
| `sim/controllers.py` | load following (LF) and the fallback F |
| `sim/mpc.py` | robust MPC (time-limited MILP, exploratory) |
| `sim/env.py`, `train.py` | RL environment and PPO training (Stable-Baselines3) |
| `sim/metrics.py` | avoidable shortfall A, certified-episode definition, Q2 tightness replay |
| `design.py` | the frozen grid (kappa, eps, d), seeds and day ranges |
| `plan.py` -> `plan_jobs.csv` | the frozen list of 1,704 jobs in randomised order |
| `scored.py`, `jobs.py`, `RUN_SCORED.sh` | resumable driver: one JSON + `.done` marker per job, per-day checkpoints, time-boxed sessions |
| `validate.py`, `validation_checks.py` | instrument checks V1-V26 -> `results/validation.json` |
| `PILOT.md`, `PLAN.md`, `FEASIBILITY.md` | development pilots (labelled pilot, development days only), run plan, compute |

Tests: `python3 -I -m pytest -q experiments/sim/tests`.
