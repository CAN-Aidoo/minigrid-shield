"""Generate experiments/plan_jobs.csv (every scored job in randomised order) and experiments/PLAN.md (summary + runtime re-projection).
Order rule (PROTOCOL 4.5): the 192 primary (unshielded) training jobs first, permuted with numpy.random.default_rng(1208).permutation;
then the 120 secondary jobs (80 in-loop R*, 40 in-loop forecast-free), permuted with the same generator (continuing its state);
then all evaluation jobs, permuted with the same generator. Held-out (P4b) jobs are listed LAST and locked until G2.
python3 experiments/plan.py [--cut1 ... --cut5]   (pre-ordered PROTOCOL section 8 cuts; all five -> plan_jobs.csv, none -> plan_jobs_uncut.csv)"""
import csv, json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import numpy as np
from experiments import design

DP3 = "--dp3" in sys.argv                                                       # DP3: robust MPC exploratory, 20 + 20 days
def _opt(k, d): return type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
NDAYS = _opt("--ndays", 300)                                                    # non-MPC days per stage (P3 and P4b); statistician sets it
CUT1 = "--cut1" in sys.argv; CUT2 = "--cut2" in sys.argv; CUT3 = "--cut3" in sys.argv; CUT4 = "--cut4" in sys.argv; CUT5 = "--cut5" in sys.argv
K, E, Dd = design.KAPPA_LEVELS, design.EPS_LEVELS_KW, design.D_LEVELS
cells = [(k, e, d) for k in K for e in E for d in Dd]; assert len(cells) == 24


def train_jobs():
    prim = [dict(phase="train_primary", kind="none", kappa=k, eps=e, d=d, seed=s, steps=design.TRAIN_STEPS) for (k, e, d) in cells for s in design.PPO_SEEDS]
    st = 1_200_000 if CUT3 else design.TRAIN_STEPS
    sec = [dict(phase="train_secondary", kind="rstar", kappa=k, eps=e, d=d, seed=s, steps=st) for (k, e, d) in cells if k >= 1.0 and not (CUT2 and e == 92.0) for s in design.INLOOP_SEEDS]
    sec += [dict(phase="train_secondary", kind="ff", kappa=k, eps=e, d=d, seed=s, steps=st) for (k, e, d) in cells if k == 1.2 and not CUT1 for s in design.INLOOP_SEEDS]
    if not (CUT1 or CUT2 or CUT3): assert len(prim) == 192 and len([j for j in sec if j["kind"] == "rstar"]) == 80 and len([j for j in sec if j["kind"] == "ff"]) == 40
    return prim, sec


def eval_jobs(stage):
    days_nm = "500-599+800-999" if stage == "P3" else "1000000-1000299"; days_mpc = "500-599" if stage == "P3" else "1000000-1000099"
    if CUT4: days_mpc = "500-549" if stage == "P3" else "1000000-1000049"
    nd_mpc = {"500-599": 100, "500-549": 50, "1000000-1000099": 100, "1000000-1000049": 50}[days_mpc]
    if DP3:
        days_mpc = "500-519" if stage == "P3" else "1000000-1000019"; nd_mpc = 20
        days_nm = (f"first {NDAYS} of 500-599,800-999" if NDAYS <= 300 else f"500-599,800-999 + {NDAYS-300} further (range to be defined)") if stage == "P3" else f"1000000-{1000000+NDAYS-1}"
    elif NDAYS != 300: raise SystemExit("--ndays requires --dp3")
    nd_nm = NDAYS if DP3 else 300
    q2d = "600-619" if stage == "P3" else f"{1000000+max(NDAYS,300)}-{1000000+max(NDAYS,300)+19}"
    jobs = []
    for (k, e, d) in cells:
        base = dict(stage=stage, kappa=k, eps=e, d=d)
        jobs.append(dict(base, ctl="LF", seed="", days=days_nm, modes="ar1")); jobs.append(dict(base, ctl="F", seed="", days=days_nm, modes="ar1"))
        for s in design.PPO_SEEDS:
            jobs.append(dict(base, ctl="RL", seed=s, days=days_nm, modes="ar1"))
            jobs.append(dict(base, ctl="RL+Rstar_C posthoc", seed=s, days=days_nm, modes="ar1; worst,bang on first 100 days"))
            if k == 1.2: jobs.append(dict(base, ctl="RL+ff posthoc", seed=s, days=days_nm, modes="ar1"))
        for s in design.INLOOP_SEEDS:
            if k >= 1.0 and not (CUT2 and e == 92.0): jobs.append(dict(base, ctl="RL inloop Rstar_C", seed=s, days=days_nm, modes="ar1"))
            if k == 1.2 and not CUT1: jobs.append(dict(base, ctl="RL inloop ff", seed=s, days=days_nm, modes="ar1"))
        jobs.append(dict(base, ctl="robust MPC" + (" (exploratory, time-limited MILP)" if DP3 else ""), seed="", days=days_mpc, modes="ar1" if (CUT5 or DP3) else "ar1; worst,bang on first 20 days"))
        for s in design.RANDOM_SEEDS: jobs.append(dict(base, ctl="random+Rstar_C", seed=s, days=days_nm, modes="ar1,uniform,bang,worst"))
        jobs.append(dict(base, ctl="Q2 tightness", seed="", days=q2d, modes="worst replay"))
    if stage == "P3":
        base = dict(stage=stage, kappa=1.0, eps=13.0, d=6)
        jobs.append(dict(base, ctl="stress RL+Rstar_C (8 policies)", seed="11-18", days="500-599", modes="ar1 bound 26; worst +13"))
        jobs.append(dict(base, ctl="stress random+Rstar_C", seed="21-25", days="500-599", modes="ar1 bound 26; worst +13"))
        jobs.append(dict(base, ctl="stress genoff+Rstar_C", seed="", days="500-599", modes="ar1 bound 26; worst +13"))
        jobs.append(dict(stage="P3", kappa="", eps="", d="", ctl="timing benchmark", seed="", days="700-709", modes="5 repeats x 10000 decisions"))
    for j in jobs:
        j["ndays"] = nd_mpc if j["ctl"].startswith("robust MPC") else (20 if j["ctl"] == "Q2 tightness" else (100 if j["ctl"].startswith("stress") else (10 if j["ctl"] == "timing benchmark" else nd_nm)))
    return jobs


def build():
    rng = np.random.default_rng(design.ORDER_SEED)
    prim, sec = train_jobs()
    prim = [prim[i] for i in rng.permutation(len(prim))]; sec = [sec[i] for i in rng.permutation(len(sec))]
    ev = eval_jobs("P3"); ev = [ev[i] for i in rng.permutation(len(ev))]
    held = eval_jobs("P4b")                                           # locked until G2; same permutation rule applied to a fresh draw
    held = [held[i] for i in rng.permutation(len(held))]
    rows = []
    for j in prim + sec: rows.append(dict(phase=j["phase"], stage="train", kappa=j["kappa"], eps_kw=j["eps"], d=j["d"], controller="PPO " + {"none": "unshielded", "rstar": "in-loop (R*,C)", "ff": "in-loop forecast-free"}[j["kind"]],
                                        seed=j["seed"], days="DEV-train 0-199", modes="ar1", steps=j["steps"]))
    for j in ev: rows.append(dict(phase="eval_P3", stage=j["stage"], kappa=j["kappa"], eps_kw=j["eps"], d=j["d"], controller=j["ctl"], seed=j["seed"], days=j["days"], modes=j["modes"], steps="", ndays=j["ndays"]))
    for j in held: rows.append(dict(phase="eval_P4b_LOCKED_until_G2", stage=j["stage"], kappa=j["kappa"], eps_kw=j["eps"], d=j["d"], controller=j["ctl"], seed=j["seed"], days=j["days"], modes=j["modes"], steps="", ndays=j["ndays"]))
    for i, r in enumerate(rows, 1): r["order"] = i
    return rows


def project(rows, costs):
    """cpu-seconds from MEASURED costs (results/pilot/costs.json)."""
    tr = costs["train"]; ep = costs["episode_s"]; mpc = costs["mpc_mean_solve_s"]
    # planning rates: the lower of the short-run measurement here and the long pilot run (1.5M steps, 1,948 steps/s unshielded; 1,476 with a shield in the loop)
    rate = {k: v["steps_per_s_learn"] for k, v in tr.items()}; rate["none"] = min(rate["none"], 1948.0); rate["rstar"] = min(rate["rstar"], 1476.0)
    tot = dict(train_primary=0.0, train_secondary=0.0, eval_nonmpc=0.0, eval_mpc=0.0, eval_q2=0.0, timing=0.0, stress=0.0)
    for r in rows:
        if r["phase"].startswith("train"):
            kind = {"PPO unshielded": "none", "PPO in-loop (R*,C)": "rstar", "PPO in-loop forecast-free": "ff"}[r["controller"]]
            tot["train_primary" if r["phase"] == "train_primary" else "train_secondary"] += r["steps"] / rate[kind]
    for r in rows:
        if not r["phase"].startswith("eval_P"): continue                         # P3 and the locked P4b both count (held-out stage runs after G2 inside the same 3-day cap)
        c = r["controller"]; k = str(r["kappa"]) if r["kappa"] != "" else None
        if c == "timing benchmark" and r["phase"] != "eval_P3": continue
        if c == "timing benchmark": tot["timing"] += 3 * 5 * 10000 * 3e-3 ; continue          # literal ff is the slowest, ~3 ms/decision upper bound
        if c.startswith("stress"):
            kk = "1.0"; n = 100 * 2; tot["stress"] += n * (ep[kk]["RL_Rstar_C"] if "RL" in c else ep[kk]["random_Rstar_C"]) * (8 if "RL" in c else 5) if "RL" in c or "random" in c else n * ep[kk]["F"]; continue
        nd = r["ndays"]
        if c == "LF": tot["eval_nonmpc"] += nd * ep[k]["LF"]
        elif c == "F": tot["eval_nonmpc"] += nd * ep[k]["F"]
        elif c == "RL": tot["eval_nonmpc"] += nd * ep[k]["RL"]
        elif c == "RL+Rstar_C posthoc": tot["eval_nonmpc"] += (nd + 200) * ep[k]["RL_Rstar_C"]
        elif c == "RL+ff posthoc": tot["eval_nonmpc"] += nd * ep[k].get("RL_ff_fast", ep[k]["RL_Rstar_C"])
        elif c.startswith("RL inloop"): tot["eval_nonmpc"] += nd * (ep[k]["RL_Rstar_C"] if "Rstar" in c else ep[k].get("RL_ff_fast", ep[k]["RL_Rstar_C"]))
        elif c.startswith("random"): tot["eval_nonmpc"] += nd * 4 * ep[k]["random_Rstar_C"]
        elif c.startswith("robust MPC"):
            extra = 0 if "worst" not in r["modes"] else 2 * 20
            tot["eval_mpc"] += (nd + extra) * 288 * mpc[k]
        elif c == "Q2 tightness": tot["eval_q2"] += 20 * 0.14 * 2
    tot["total_cpu_s"] = sum(tot.values()); tot["wall_days_2vcpu"] = tot["total_cpu_s"] / 2 / 86400
    return tot


if __name__ == "__main__":
    rows = build(); cols = ["order", "phase", "stage", "kappa", "eps_kw", "d", "controller", "seed", "days", "modes", "steps"] + (["ndays"] if DP3 else [])
    ALLCUTS = CUT1 and CUT2 and CUT3 and CUT4 and CUT5
    suffix = ("_cut1" if CUT1 else "") + ("_cut2" if CUT2 else "") + ("_cut3" if CUT3 else "") + ("_cut4" if CUT4 else "") + ("_cut5" if CUT5 else "")
    fname = ("plan_jobs_dp3.csv" if DP3 else "plan_jobs.csv") if ALLCUTS else ("plan_jobs_uncut.csv" if not suffix else f"plan_jobs{suffix}.csv")   # main plan = cuts (1)-(5), pending statistician confirmation
    with open(os.path.join(ROOT, "experiments", fname), "w", newline="") as f:
        w = csv.DictWriter(f, cols); w.writeheader(); [w.writerow({c: r.get(c, "") for c in cols}) for r in rows]
    cp = os.path.join(ROOT, "results", "pilot", "costs.json")
    out = dict(jobs=len(rows), by_phase={ph: sum(1 for r in rows if r["phase"] == ph) for ph in dict.fromkeys(r["phase"] for r in rows)})
    if os.path.exists(cp): out["projection"] = project(rows, json.load(open(cp)))
    print(json.dumps(out, indent=1))
