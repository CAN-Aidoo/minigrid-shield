"""PILOT - development data only, not a result. Variance-components measurement for Q3 day sizing (DP3). DEVELOPMENT seeds only.
Per (eps, PPO seed): train unshielded PPO (frozen settings: 1.5M steps, final checkpoint) at kappa 1.2, d 6 on DEV-train days, then evaluate
unshielded / R*+C post hoc / forecast-free post hoc on 100 development days (210-299 and 300-309); LF and F once per eps.
Resumable (done-markers). Output: results/pilot/q3_variance/. Usage: python -I experiments/q3_variance.py [--workers 2] [--seeds 11,12,13,14] [--steps N]"""
import json, os, sys, time, csv
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
KAPPA, D, EPS_LIST = 1.2, 6, (13, 92)
DAYS = list(range(210, 300)) + list(range(300, 310)) if "--smoke" not in sys.argv else [210, 211]
OUT = os.path.join(ROOT, "results", "pilot", "q3_variance" if "--smoke" not in sys.argv else "q3_smoke")


def job(args):
    eps, seed, steps = args
    from experiments import design
    from experiments.jobs import is_done, save_job, evaluate_rows
    from experiments.sim import LoadFollowing, FallbackController, KindShielded
    from experiments.rl_eval import PolicyController
    from experiments.train import train
    assert max(DAYS) < 400 and min(DAYS) >= 200
    p = design.cell_params(KAPPA, eps, D); od = os.path.join(OUT, "jobs"); cell = dict(kappa=KAPPA, eps_kw=eps, d=D)
    if seed is None:
        for nm, mk in (("LF", LoadFollowing), ("F", FallbackController)):
            name = f"{nm}_e{eps}"
            if not is_done(od, name):
                save_job(od, name, dict(controller=nm, eps_kw=eps, policy_seed=None, episodes=evaluate_rows(p, mk, [("ar1", DAYS)])), cell=cell)
        return f"LF/F eps {eps}"
    tdir = os.path.join(od, f"policy_e{eps}_s{seed}"); tn = f"train_e{eps}_s{seed}"
    if not is_done(od, tn):
        log = train(KAPPA, eps, D, seed, "none", steps, tdir); log.pop("manifest", None)
        save_job(od, tn, dict(train=log), seed=seed, cell=cell)
    pol = lambda: PolicyController(os.path.join(tdir, "policy.zip"))
    for nm, mk in (("RL", pol), ("RL_Rstar_C", lambda: KindShielded(pol(), "rstar")), ("RL_ff", lambda: KindShielded(pol(), "ff"))):
        name = f"{nm}_e{eps}_s{seed}"
        if not is_done(od, name):
            save_job(od, name, dict(controller=nm, eps_kw=eps, policy_seed=seed, episodes=evaluate_rows(p, mk, [("ar1", DAYS)])), seed=seed, cell=cell)
    return f"policy eps {eps} seed {seed}"


def table():
    od = os.path.join(OUT, "jobs"); rows = []
    for f in sorted(os.listdir(od)):
        if f.endswith(".json") and not f.startswith("train_"):
            j = json.load(open(os.path.join(od, f)))
            for r in j["episodes"]:
                rows.append(dict(policy_seed=j["policy_seed"], controller=j["controller"], eps_kw=j["eps_kw"], day=r["day"], fuel_l=r["fuel"], fuel_adj_l=r["fuel_adj"],
                                 unserved_kwh=r["U"], unserved_fallback_kwh=r["U_F"], A_kwh=r["A"], certified=int(r["certified"]), interventions=r["interventions"]))
    w = csv.DictWriter(open(os.path.join(OUT, "q3_variance_table.csv"), "w", newline=""), fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    from experiments import provenance
    json.dump(dict(label="PILOT - development data only, not a result; variance components only", kappa=KAPPA, d=D, eps_kw=list(EPS_LIST), days=DAYS, rows=len(rows),
                   manifest=provenance.manifest(seed=None, cell=dict(kappa=KAPPA, d=D))), open(os.path.join(OUT, "manifest.json"), "w"), indent=1)
    return len(rows)


if __name__ == "__main__":
    import multiprocessing as mp
    a = sys.argv; opt = lambda k, d: a[a.index(k) + 1] if k in a else d
    seeds = [int(x) for x in opt("--seeds", "11,12,13,14").split(",")]; steps = int(float(opt("--steps", "1500000"))); W = int(opt("--workers", "2"))
    os.makedirs(os.path.join(OUT, "jobs"), exist_ok=True)
    work = [(e, None, steps) for e in EPS_LIST] + [(e, s, steps) for s in seeds for e in EPS_LIST]
    t0 = time.time()
    with mp.get_context("spawn").Pool(W) as pool:
        for r in pool.imap_unordered(job, work): print(f"{time.time()-t0:7.0f}s done {r}", flush=True)
    print("rows", table())
