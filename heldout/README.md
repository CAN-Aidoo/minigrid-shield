# Held-out confirmation set
Defined in PROTOCOL.md section 3. Do not open, list or generate before gate G2 is approved; the plugin's hook blocks access.

**Definition only. No held-out data exist and none were generated when this file was written (2026-12-08, protocol-architect).**

## What the set is
- A set of synthetic days produced by a generator plus seeds. There is no stored dataset: the days are recomputed, deterministically,
  by the generator at the frozen commit.
- Generator: `experiments.sim.scenario.make_scenario(params, seed, n_days=1, error_mode=<mode>)` at the scored-run commit tagged
  after G1 (hashes of `experiments/sim/*.py` recorded in every result manifest). Params: `MinigridParams()` defaults with only
  kappa, d_steps and eps_frac set per cell (PROTOCOL.md 4.1: eps in {0, 13, 53, 92} kW, d in {2, 6}, kappa in {1.2, 1.0, 0.5}).
- Seeds:
  - 1,000,000 to 1,000,699 (700 days; DP3 sizing, was 300): Q1, Q3, Q4 and Q5 confirmation for the non-MPC controllers, error mode `ar1`; robust MPC (exploratory) uses
    the first 20 (1,000,000 to 1,000,019). Extra Q1 error modes (PROTOCOL.md section 3): random policies `uniform`, `bang`,
    `worst` on every day; RL + (R*, C) post hoc `worst` and `bang` on the first 100 days; robust MPC on the first 20 days.
  - 1,001,000 to 1,001,019 (20 days; moved by DP3 sizing from 1,000,300-1,000,319): Q2 adversarial confirmation (error mode `worst`, truth = nhat + eps).
- These seeds are disjoint from every development, calibration and evaluation seed (development, calibration and evaluation seeds are all < 3,000: evaluation 500-599, 800-999, 2000-2399; PROTOCOL.md section 3 table and Deviations).
  `make_scenario` refuses seeds >= 1,000,000 (`HELDOUT_SEED_MIN` in `params.py`), so nothing can be produced by accident.

## Rules
1. Before G1: nothing. After G1 and before G2: the generator may be frozen and the unlock written, but no held-out day is computed,
   listed or stored. After G2 is approved: one confirmation run (PROTOCOL.md 5.7), exactly once.
2. The unlock is the only allowed change to the generator path: an explicit `allow_heldout=True` argument that checks that G2 is
   approved in `.lab/gates.json`. No line that computes PV, load, net load or forecast errors may change.
3. The confirmation run uses the frozen policies (no retraining, no tuning), every controller and every cell, and the decision rules
   of PROTOCOL.md section 2 unchanged. Results go to `results/raw/heldout/` with manifests; the statistician adds them to
   `paper/numbers.tex` labelled "held-out".
4. If anything (a script, a log, a figure) touches these seeds before G2, raise RED in `.lab/ALERTS.md`.
