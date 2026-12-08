"""PILOT - development data only, not a result. Timing proxies for comparators not yet implemented:
(a) robust-MPC-like LP (HiGHS via scipy linprog, continuous relaxation, no binaries) per solve; (b) forecast-free rollout shield
(per-step fallback rollout with plant_step, 4 candidate edits) per call. Prints JSON."""
import os, sys, time, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import numpy as np, scipy, scipy.sparse as sp
from scipy.optimize import linprog
from experiments.sim import MinigridParams, make_scenario, plant_step

p = MinigridParams(); s = make_scenario(p, 3)


def solve(H, t, soc, rem):
    dt = p.dt_h; ub = s.ub[t:t + H]
    # vars: g(H), pd(H), pc(H), u(H), sd(H), soc(H+1)  -> 5H + H + 1
    n = 6 * H + 1; ig = np.arange(H); ipd = H + ig; ipc = 2 * H + ig; iu = 3 * H + ig; isd = 4 * H + ig; isoc = 5 * H + np.arange(H + 1)
    c = np.zeros(n); c[ig] = p.fuel_a * dt + p.fuel_b * dt / p.pg_max; c[iu] = p.voll_l_per_kwh * dt
    # equalities: balance and soc dynamics
    Ab = sp.lil_matrix((2 * H + 1, n)); bb = np.zeros(2 * H + 1)
    for k in range(H):
        Ab[k, ig[k]] = 1; Ab[k, ipd[k]] = 1; Ab[k, iu[k]] = 1; Ab[k, ipc[k]] = -1; Ab[k, isd[k]] = -1; bb[k] = ub[k]
        Ab[H + k, isoc[k + 1]] = 1; Ab[H + k, isoc[k]] = -1; Ab[H + k, ipd[k]] = dt / p.eta_d; Ab[H + k, ipc[k]] = -dt * p.eta_c
    Ab[2 * H, isoc[0]] = 1; bb[2 * H] = soc
    bounds = [(0, 0 if k < rem else p.pg_max) for k in range(H)] + [(0, p.p_inv_kw)] * (2 * H) + [(0, None)] * (2 * H) + [(p.soc_min, p.soc_max)] * (H + 1)
    t0 = time.perf_counter(); r = linprog(c, A_eq=Ab.tocsr(), b_eq=bb, bounds=bounds, method="highs"); dtm = time.perf_counter() - t0
    return dtm, r.status


out = {"scipy": scipy.__version__, "label": "PILOT - development data only, not a result"}
for H in (72, 144, 288):
    ts = []
    for i in range(15):
        d, st = solve(H, 20 * i, 0.7 * p.batt_kwh, 3); ts.append(d); assert st in (0, 2), st   # 0 optimal, 2 infeasible (kept: still a timing)
    out[f"lp_H{H}_median_ms"] = 1000 * float(np.median(ts))
    out[f"lp_H{H}_p90_ms"] = 1000 * float(np.percentile(ts, 90))
for H in (12, 72, 288):
    t0 = time.perf_counter(); N = 300
    for i in range(N):
        for cand in range(4):
            soc, gen_on, rem = 0.7 * p.batt_kwh, False, 0
            for k in range(H):
                o = plant_step(p, soc, gen_on, rem, True, 1.0, 1.0, 0.0, 80.0); soc, gen_on, rem = o["soc"], o["gen_on"], o["rem"]
    out[f"rollout_shield_H{H}_per_call_ms"] = 1000 * (time.perf_counter() - t0) / N
print(json.dumps(out, indent=1))
