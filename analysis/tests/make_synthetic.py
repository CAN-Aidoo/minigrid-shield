"""SYNTHETIC job files for testing analysis/analyse.py. Not data, not a result: every number is drawn from a fixed RNG with
PLANTED effects, so the test can check that the pipeline recovers them. Never writes into results/.

Planted truth (fuel-adjusted L/day; LF mean 250, saving S = 25, i.e. S/LF = 0.10):
  kappa 1.2: G_R* = 0.20 / 0.20 / 0.50 / 1.20 and G_ff = 0.50 / 0.60 / 0.50 / 0.30 at eps 0 / 13 / 53 / 92
             -> DeltaG = -0.30 (supported), -0.40 (supported), 0.00 (not supported), +0.90 (clause 3 fires: refuted)
  kappa <= 1.0: forecast-free = fallback F (LF + 40 L).  One certified Q1 counterexample (random+(R*,C), kappa 1.0, eps 13,
  d 6, seed 21, mode worst, A = 0.5 kWh). Q2: one cell (kappa 1.0, eps 0, d 2) with 2 surviving states.
Usage: python3 -I analysis/tests/make_synthetic.py OUTDIR PLAN_OUT [--days N] [--mpc-days M]"""
import csv, hashlib, json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ANA = os.path.dirname(HERE); ROOT = os.path.dirname(ANA)
sys.path.insert(0, ANA)
from analyse import jname, PHASE, MPC_NAME

G_R = {0.0: 0.20, 13.0: 0.20, 53.0: 0.50, 92.0: 1.20}; G_F = {0.0: 0.50, 13.0: 0.60, 53.0: 0.50, 92.0: 0.30}
POOL = list(range(500, 600)) + list(range(800, 1000)) + list(range(2000, 2400))


def save(d, name, obj):
    j = os.path.join(d, name + ".json"); json.dump(dict(label="SYNTHETIC TEST FIXTURE - not a result", job=name, **obj), open(j, "w"))
    open(os.path.join(d, name + ".done"), "w").write(hashlib.sha256(open(j, "rb").read()).hexdigest())


def ep(day, mode, fuel, cert=True, A=0.0, U=0.0, mpc=False, rng=None):
    r = dict(day=day, mode=mode, certified=cert, A=A, U=U, U_F=0.0, fuel=fuel + 1.0, fuel_adj=fuel, starts=2, interventions=10,
             c_blocked=1, cannot_certify=0, ctl_s=0.01)
    if mpc:
        r["mpc"] = dict(solves=288, limit_hits=250, no_incumbent=0, interventions=3, steps=288, solve_time_s=200.0, c_blocked=0)
        r["mpc_gaps"] = list(np.abs(rng.normal(0.2, 0.1, 288))); r["mpc_abs_gaps_L"] = list(np.abs(rng.normal(1.0, 0.5, 288)))
    return r


def main(out, plan_out, ndays=40, mpc_days=5):
    os.makedirs(out, exist_ok=True)
    rows = list(csv.DictReader(open(os.path.join(ROOT, "experiments", "plan_jobs.csv"))))
    for r in rows:                                                          # test plan: fewer days, same jobs and names
        if r["phase"] == PHASE["p3"] and r["ndays"] == "700": r["ndays"] = str(ndays)
        if r["phase"] == PHASE["p3"] and r["controller"] == MPC_NAME: r["ndays"] = str(mpc_days)
    with open(plan_out, "w", newline="") as fh:
        w = csv.DictWriter(fh, list(rows[0]), lineterminator="\n"); w.writeheader(); w.writerows(rows)
    days = POOL[:ndays]; rng = np.random.default_rng(7)
    LF = {}; S = 25.0
    for r in [x for x in rows if x["phase"] == PHASE["p3"]]:
        ctl = r["controller"]; name = jname(r)
        if ctl == "timing benchmark":
            save(out, "timing_benchmark", dict(impl={k: dict(median_us=m, p99_us=3 * m, cv=0.02, repeat_medians_us=[m] * 5) for k, m in (("rstar_C", 40.0), ("ff_fast", 35.0), ("ff_literal", 900.0))}, n_dec=10000, repeats=5)); continue
        if ctl.startswith("stress"):
            eps_ = [ep(dy, m, 250.0, cert=False, A=(0.8 if (m == "worst" and "genoff" in ctl and dy % 3 == 0) else 0.0)) for m in ("ar1", "worst") for dy in range(500, 600)]
            save(out, name, dict(cell=dict(kappa=1.0, eps_kw=13, d=6), episodes=eps_, n_A_gt_tau=sum(x["A"] > 1e-6 for x in eps_))); continue
        k, e, d = float(r["kappa"]), float(r["eps_kw"]), int(float(r["d"])); seed = int(r["seed"]) if r["seed"].isdigit() else None
        key = (k, e, d)
        if key not in LF:
            base = np.random.default_rng(int(k * 1000 + e * 10 + d))
            LF[key] = dict(zip(days, 250.0 + 40.0 * base.standard_normal(len(days))))
        lf = LF[key]
        if ctl == "Q2 tightness":
            surv = 2 if key == (1.0, 0.0, 2) else 0
            save(out, name, dict(cell=dict(kappa=k, eps_kw=e, d=d), days=list(range(600, 620)), n_states=5760, testable=1000, excluded_infeasible=4000,
                                 excluded_floor=760, broke_decision=1000 - surv, broke_descriptive=10, survived=[[600, 3, "on"]] * surv)); continue
        ps = np.random.default_rng((seed or 0) * 7919 + int(k * 100) + int(e) * 13 + d)
        a_i = 3.0 * ps.standard_normal()                                     # policy effect on RL fuel
        gR = G_R[e] if k == 1.2 else 0.4; gF = G_F[e] if k == 1.2 else None
        def fuel_for(kind, dy):
            rl = lf[dy] - S + a_i + 0.5 * np.sin(dy)
            if kind == "RL": return rl
            if kind == "RS": return rl + gR * S + 1.0 * np.cos(dy * 1.3 + (seed or 0))
            if kind == "FF": return rl + gF * S + 1.0 * np.sin(dy * 0.7 + (seed or 0))
            if kind == "IN": return rl + 0.8 * gR * S
        modes = [("ar1", days)]
        if ctl == "LF": eps_ = [ep(dy, "ar1", lf[dy]) for dy in days]
        elif ctl == "F": eps_ = [ep(dy, "ar1", lf[dy] + 40.0) for dy in days]
        elif ctl == "RL": eps_ = [ep(dy, "ar1", fuel_for("RL", dy), cert=False) for dy in days]
        elif ctl == "RL+Rstar_C posthoc": eps_ = [ep(dy, m, fuel_for("RS", dy)) for m, ds in (("ar1", days), ("worst", days[:10]), ("bang", days[:10])) for dy in ds]
        elif ctl == "RL+ff posthoc": eps_ = [ep(dy, "ar1", fuel_for("FF", dy), cert=False) for dy in days]
        elif ctl == "RL inloop Rstar_C": eps_ = [ep(dy, "ar1", fuel_for("IN", dy)) for dy in days]
        elif ctl == "random+Rstar_C":
            eps_ = [ep(dy, m, 300.0, A=(0.5 if (key == (1.0, 13.0, 6) and seed == 21 and m == "worst" and dy == days[3]) else 0.0))
                    for m in ("ar1", "uniform", "bang", "worst") for dy in days]
        elif ctl == MPC_NAME: eps_ = [ep(dy, "ar1", lf[dy] - 0.3 * S, mpc=True, rng=rng) for dy in days[:mpc_days]]
        else: raise SystemExit("unknown " + ctl)
        save(out, name, dict(cell=dict(kappa=k, eps_kw=e, d=d), seed=seed, episodes=eps_))
    return out


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    opt = lambda n, dflt: int(sys.argv[sys.argv.index(n) + 1]) if n in sys.argv else dflt
    main(a[0], a[1], opt("--days", 40), opt("--mpc-days", 5))
