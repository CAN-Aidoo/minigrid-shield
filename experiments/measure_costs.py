"""Measure per-job costs for the runtime re-projection (PROTOCOL DF6). Development data only; writes results/pilot/costs.json.
Run with the torch venv on an otherwise idle host:  /tmp/rlvenv/bin/python -I experiments/measure_costs.py"""
import json, os, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import numpy as np
from experiments.sim.env import ff_n_last
from experiments import design, provenance
from experiments.train import train
from experiments.rl_eval import PolicyController
from experiments.sim import LoadFollowing, FallbackController, RandomController, KindShielded
from experiments.sim.metrics import run_episode

OUT = os.path.join(ROOT, "results", "pilot", "costs.json")
STEPS = 40960
c = dict(label="DEVELOPMENT cost measurement, not a result", train={}, episode_s={}, host=provenance.manifest(extra={})["cpu"])
paths = {}
for kind in ("none", "rstar", "ff"):
    k = 1.2; d = tempfile.mkdtemp(prefix=f"cost_{kind}_"); t0 = time.perf_counter()
    log = train(k, 53, 6, 11, kind, STEPS, d)
    c["train"][kind] = dict(steps=STEPS, wall_s=time.perf_counter() - t0, steps_per_s_learn=log["steps_per_s"]); paths[kind] = os.path.join(d, "policy.zip")
    print("train", kind, c["train"][kind], flush=True)
days = list(range(0, 6))
def per_episode(mk, kappa, eps=53, d=6, mode="ar1"):
    p = design.cell_params(kappa, eps, d); ts = []
    for s in days:
        t0 = time.perf_counter(); run_episode(p, mk(), s, mode); ts.append(time.perf_counter() - t0)
    return float(np.mean(ts[1:]))      # first day pays scenario generation
for kappa in design.KAPPA_LEVELS:
    pol = lambda: PolicyController(paths["none"])
    c["episode_s"][str(kappa)] = dict(
        LF=per_episode(LoadFollowing, kappa), F=per_episode(FallbackController, kappa),
        RL=per_episode(pol, kappa), RL_Rstar_C=per_episode(lambda: KindShielded(pol(), "rstar"), kappa),
        RL_ff_fast=per_episode(lambda: KindShielded(pol(), "ff"), kappa),
        RL_inloop_Rstar=per_episode(lambda: PolicyController(paths["rstar"]), kappa), random_Rstar_C=per_episode(lambda: KindShielded(RandomController(1), "rstar"), kappa))
    print(kappa, c["episode_s"][str(kappa)], flush=True)
# literal forward-rollout forecast-free shield (kappa 1.2 only matters; others are F): per episode on 2 days
from experiments.sim.reserve import ff_shield_action_literal, ff_bound
class FFLit:
    def __init__(self, inner): self.inner = inner; self.name = "ff_lit"; self.last_level = 0; self.last_info = {}
    def reset(self, env): self.inner.reset(env)
    def act(self, env):
        p = env.p; t = env.t; ub = ff_bound(ff_n_last(env.scn, t), p.horizon + 1, design.N_MAX_KW, design.R_MAX_KW)
        a, l, i = ff_shield_action_literal(p, env.soc, env.gen_on, env.rem, ub, self.inner.act(env), H=p.horizon); self.last_level = l; self.last_info = i; return a
p = design.cell_params(1.2, 53, 6); ts = []
for s in (0, 1, 2):
    t0 = time.perf_counter(); run_episode(p, FFLit(PolicyController(paths["none"])), s); ts.append(time.perf_counter() - t0)
c["episode_s"]["1.2"]["RL_ff_literal"] = float(np.mean(ts[1:]))
mp = os.path.join(ROOT, "results", "pilot", "v19de")
c["mpc_mean_solve_s"] = {str(k): json.load(open(os.path.join(mp, f"v19de_kappa{k}.json")))["mean_solve_s"] for k in design.KAPPA_LEVELS if os.path.exists(os.path.join(mp, f"v19de_kappa{k}.json"))}
os.makedirs(os.path.dirname(OUT), exist_ok=True); json.dump(c, open(OUT, "w"), indent=1); print(json.dumps(c, indent=1))
