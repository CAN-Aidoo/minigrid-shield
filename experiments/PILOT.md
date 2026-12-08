# PILOT - development data only, not a result

Purpose: charter condition 4 (measure RL training cost on this 2-vCPU workspace before G1). Nothing here is a finding. No fuel,
unserved-energy or return numbers are reported as results; returns appear only as a convergence-shape signal (steps to plateau).
Data: synthetic DEV scenarios only (train seeds 0-39, DEV-eval seeds 50-59); no `heldout/` access; nothing written to `results/`.
Raw logs: `experiments/pilot_logs/*.json` (+ `.out`); scripts: `experiments/pilot/pilot_ppo.py`, `experiments/pilot/microbench.py`.
Host: 2 vCPU, 7.8 GB RAM, Linux, Python 3.13.18, no GPU.

## 1. Install (MEASURED)
- Choice: stable-baselines3 + torch (not a numpy PPO). Reason: install is cheap here and SB3 is the standard reference.
- `pip install torch stable-baselines3` into a venv with system site packages (`/tmp/rlvenv`, outside the repo): 63 s wall.
  Installed torch 2.15.0, stable-baselines3 2.9.2, gymnasium 1.4.0 (triton 3.9.0, CUDA 13 wheels).
- Size: venv 5.2 GB (torch 1.2 GB, nvidia-* 3.0 GB, triton 1.0 GB). The CPU-only wheel index `download.pytorch.org/whl/cpu` is
  blocked by the agent proxy (HTTP 403), so the default PyPI build with CUDA libraries came in. Unused but harmless; disk was ample.
- Pin for reproduction: the three versions above.

## 2. Environment alone (MEASURED, `MinigridEnv.step`, random actions, 1 process)
| Setting | steps/s |
|---|---|
| no shield | 40,151 |
| R* shield, H = 288 | 11,803 |
| R* shield, H = 72 | 14,562 |
First scenario generation costs about 3 s (pvlib import and clear-sky lookup), then about 30 ms per new scenario; scenarios are cached.

## 3. PPO training (MEASURED; one configuration)
Config: SB3 PPO, MlpPolicy [64, 64], n_steps 2048, batch 256, 5 epochs, lr 3e-4, gamma 0.995, GAE 0.95, reward normalisation,
1 env, 1 torch thread, seed 0, 3-dim action, 11-dim observation, 1-day episodes, defaults of `MinigridParams` (kappa 1.2, d 3, eps 10%),
unshielded. DEV-eval every 75k steps on 10 DEV-eval days.
| Quantity | Value |
|---|---|
| Throughput, 1 process, whole run incl. evals | 1,948 steps/s (1.5M steps in 770 s) |
| Wall time per 100k steps | about 51 s (unshielded); about 62-68 s with the R* shield in the training loop (100k run: 1,476 steps/s incl. startup) |
| Two processes at once (2 seeds, 300k each) | 1,979 and 1,956 steps/s each: scaling across the 2 vCPU is about 2.0x |
| Time to plateau (first checkpoint at 95% of the eval-curve improvement, rolling mean of 3) | 1.2M steps, 611 s; 90% at 1.05M (538 s); the curve was still creeping up at 1.5M (98% only at the last checkpoint) |
Caveats: one seed, 10 DEV-eval days, a transient collapse between 600k and 675k steps, and no hyperparameter search. Treat 1.2-1.5M
steps per run as the planning figure; a different reward scale or a harder cell (kappa < 1, shield in the loop) may move it.

## 4. Proxies for comparators not yet implemented (MEASURED microbenchmarks; the comparators themselves are UNIMPLEMENTED)
- Robust-MPC-like LP (continuous relaxation, no commitment binaries, HiGHS via scipy): median 2.8 ms (H = 72), 5.7 ms (H = 144),
  10.8 ms (H = 288) per solve. A real MILP with generator on/off and minimum load will be slower (assume 5x for planning; UNVERIFIED).
- Forecast-free rollout shield (4 candidate edits, each an H-step plant rollout in Python): 0.05 ms (H = 12), 0.29 ms (H = 72),
  1.25 ms (H = 288) per decision, which adds to the 0.51 ms per RL step: about 1,240 steps/s (H = 72) or 570 steps/s (H = 288) in training.

## 5. Compute projection (cpu-seconds from the rates above; wall = cpu / 2 using the measured 2.0x scaling)
Assumptions: unshielded RL trained once per (d, kappa) cell, shielded variants (R* and rollout) once per (eps, d, kappa) cell, one
policy per cell and seed; 100 held-out days x 288 steps per MPC cell; held-out RL evaluation, adversarial grid and load-following
are negligible (seconds per cell); no reruns.
| Plan | Cells (eps x d x kappa) | Seeds | Steps/run | Rollout H | Total cpu-s | Wall on 2 vCPU |
|---|---|---|---|---|---|---|
| Full planned grid | 6 x 4 x 3 = 72 | 10 | 1.5M | 72 | 1.72M | 9.9 days |
| Full planned grid | 72 | 10 | 1.5M | 288 | 2.75M | 15.9 days |
| Middle | 5 x 4 x 3 = 60 | 5 | 1.5M | 72 | 0.73M | 4.2 days |
| Recommended cut | 4 x 3 x 2 = 24 | 5 | 1.2M | 72 | 0.24M | 1.4 days |
| Recommended cut, S = 1.5M | 24 | 5 | 1.5M | 72 | 0.30M | 1.7 days |
| Recommended cut, rollout H = 288 | 24 | 5 | 1.2M | 288 | 0.38M | 2.2 days |
| Recommended cut, rollout H = 288, MPC as MILP (5x) | 24 | 5 | 1.2M | 288 | 0.41M | 2.4 days |
Three days is 0.52M cpu-s on this workspace.

## 6. Recommendation
The full grid (6 eps x 4 d x 3 kappa x 10 seeds x 3 trained controllers) does NOT fit in about 3 days (10 to 16 days).
Cut to: eps 4 levels (0, low, realistic, forecast-free top), d 3 levels, kappa 2 levels (one above 1 and one in 0.4-0.8 so the
undersized regime binds; see VALIDATION.md design diagnostic), 5 seeds, 1.2-1.5M steps per run: 1.4 to 2.4 days of wall time,
leaving 20-50% slack. If the headline cell survives the cut, add seeds 6-10 for that single cell only (about 15k cpu-s per
5 extra seeds per controller). Further savings if needed, in order: warm-start shielded policies from the unshielded policy
(not tested), use rollout H = 72 instead of 288, drop eps levels between 0 and the realistic one. Record the cut as a dated deviation
or fix it in PROTOCOL.md at G1; the adversarial tightness grid and the load-following baseline are negligible in cost.
Open: the rollout shield and the robust MPC are not implemented yet, so their rows are proxies; re-measure after implementation.
