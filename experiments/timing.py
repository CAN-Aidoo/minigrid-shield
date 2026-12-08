"""Per-decision timing of the three certificate implementations (PROTOCOL 4.5, V24): (R*, C) closed form, forecast-free fast
(backward recursion on ub^ff), forecast-free literal rollout. Interleaved in random order (seed 1208); `repeats` repeats of `n_dec`
decisions on the given days; random states and actions."""
import os, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import numpy as np
from experiments.sim.env import ff_n_last
from experiments import design
from experiments.sim import make_scenario, shield_action
from experiments.sim.reserve import ff_bound, ff_shield_action_literal


def time_impls(repeats=5, n_dec=10000, days=range(0, 10), kappa=1.2, eps_kw=53, d=6):
    p = design.cell_params(kappa, eps_kw, d); H = p.horizon; rng = np.random.default_rng(design.ORDER_SEED)
    scn = {s: make_scenario(p, s) for s in days}
    states = []
    for i in range(n_dec):
        s = int(rng.choice(list(days))); t = int(rng.integers(0, 288)); g_on = bool(rng.random() < 0.5)
        states.append((s, t, g_on, int(rng.integers(0, d + 1)) if g_on else 0, float(rng.uniform(p.soc_min, p.soc_max)), (float(rng.random() < 0.5), float(rng.random()), float(rng.random()))))
    nm, rm = design.N_MAX_KW, design.R_MAX_KW
    def run_one(kind):
        ts = np.empty(len(states))
        for i, (s, t, g_on, rem, soc, a) in enumerate(states):
            sc = scn[s]
            t0 = time.perf_counter()
            if kind == "rstar_C": shield_action(p, soc, g_on, rem, sc.ub[t:], a, H=H)
            else:
                ub = ff_bound(ff_n_last(sc, t), H + 1, nm, rm)
                if kind == "ff_fast": shield_action(p, soc, g_on, rem, ub, a, H=H)
                else: ff_shield_action_literal(p, soc, g_on, rem, ub, a, H=H)
            ts[i] = time.perf_counter() - t0
        return ts * 1e6
    kinds = ["rstar_C", "ff_fast", "ff_literal"]; meds = {k: [] for k in kinds}; allt = {k: [] for k in kinds}
    for rep in range(repeats):
        for k in rng.permutation(kinds):
            ts = run_one(str(k)); meds[str(k)].append(float(np.median(ts))); allt[str(k)].append(ts)
    return dict(impl={k: dict(median_us=float(np.median(meds[k])), p99_us=float(np.percentile(np.concatenate(allt[k]), 99)), cv=float(np.std(meds[k]) / np.mean(meds[k])),
                              repeat_medians_us=meds[k]) for k in kinds}, n_dec=n_dec, repeats=repeats)
