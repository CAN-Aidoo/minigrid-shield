"""Scored-job driver (PROTOCOL 4.5 order). Runs experiments/plan_jobs.csv in order with 2 worker processes, phase by phase
(train_primary -> train_secondary -> eval_P3 -> timing), writing results/scored/<job>.json + .done and committing every N jobs.
Resumable: finished jobs (json + matching .done) are skipped, so after a container replacement just start it again.

Guards (it refuses to start unless all hold):  --confirmed-by-statistician (cuts (1)-(5) confirmed, PROTOCOL Deviations),
G1 approved in .lab/gates.json, clean code tree (experiments/, analysis/, PROTOCOL.md unmodified vs HEAD). P4b (held-out) is refused
unless G2 is approved.  No scored result exists before this is run.

  nohup python3 -I experiments/scored.py --confirmed-by-statistician --commit-every 10 --push > results/scored/driver.log 2>&1 &
(use /tmp/rlvenv/bin/python, the torch venv, for the python above)."""
import argparse, concurrent.futures as cf, csv, json, multiprocessing as mp, os, subprocess, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
from experiments import design
DRY = bool(os.environ.get("SCORED_DRYRUN"))          # pipeline test on DEV spare days 250-259 only, 20k-step training, output in results/pilot/scored_dryrun
OUT = os.path.join(ROOT, "results", "pilot", "scored_dryrun") if DRY else os.path.join(ROOT, "results", "scored")
EVAL_NM = list(range(250, 254)) if DRY else list(range(500, 600)) + list(range(800, 1000)) + list(range(2000, 2400))   # DP3 sizing: 700 evaluation days
EVAL_MPC = list(range(250, 251)) if DRY else list(range(500, 550))                         # cut (4): MPC on 500-549
Q2_DAYS = list(range(255, 257)) if DRY else list(range(600, 620))


def jname(r): return "{:04d}_{}_{}_k{}_e{}_d{}_s{}".format(int(r["order"]), r["phase"], r["controller"].replace(" ", "").replace("+", "p").replace("(", "").replace(")", "").replace(",", "").replace("*", "S"),
                                                        r["kappa"], r["eps_kw"], r["d"], r["seed"])
def tdir(kind, k, e, d, s): return os.path.join(OUT, "policies", f"{kind}_k{k}_e{int(float(e))}_d{d}_s{s}")


def run_job(r):
    sys.path.insert(0, ROOT)
    import numpy as np
    from experiments import jobs
    from experiments.sim import LoadFollowing, FallbackController, RandomController, KindShielded, GenOff, MinigridParams
    from experiments.sim.metrics import q2_day, TAU_A
    from experiments.sim import make_scenario
    name = jname(r); label = "SCORED (P3 evaluation stage)"
    if jobs.is_done(OUT, name): return name, "skipped"
    k, e, d = float(r["kappa"] or 0), float(r["eps_kw"] or 0), int(float(r["d"] or 0)); ph = r["phase"]; ctl = r["controller"]
    t0 = time.time()
    if ph.startswith("train"):
        from experiments.train import train
        kind = {"PPO unshielded": "none", "PPO in-loop (R*,C)": "rstar", "PPO in-loop forecast-free": "ff"}[ctl]
        dd = tdir(kind, k, e, d, r["seed"]); log = train(k, e, d, int(r["seed"]), kind, 20000 if DRY else int(r["steps"]), dd, eval_every=None if DRY else 100000, train_seeds=range(0, 20) if DRY else None, eval_seeds=range(200, 202) if DRY else None)
        jobs.save_job(OUT, name, dict(train=log, cell=dict(kappa=k, eps_kw=e, d=d)), label=label, seed=int(r["seed"]), cell=dict(kappa=k, eps_kw=e, d=d, kind=kind)); return name, "trained"
    if ph != "eval_P3": raise SystemExit("only P3 jobs are runnable; P4b is locked until G2")
    if ctl == "timing benchmark": return name, "deferred"
    from experiments.rl_eval import PolicyController
    p = design.cell_params(k, e, d) if r["kappa"] != "" else None
    def pol(kind, s): return PolicyController(os.path.join(tdir(kind, k, e, d, s), "policy.zip"))
    seed = int(r["seed"]) if str(r["seed"]).isdigit() else None
    EVAL_NM, EVAL_MPC = globals()["EVAL_NM"], globals()["EVAL_MPC"]
    if r.get("ndays"):                                                       # DP3 plan (plan_jobs_dp3.csv): day counts come from the plan
        n = int(r["ndays"])
        if ctl.startswith("robust MPC"): EVAL_MPC = EVAL_NM[:1] if DRY else list(range(500, 500 + n))      # DP3: 500-519
        elif not DRY:
            if n > len(EVAL_NM): raise SystemExit(f"ndays {n} > evaluation pool {len(EVAL_NM)} (500-599, 800-999, 2000-2399)")
            EVAL_NM = EVAL_NM[:n]
    nm = [("ar1", EVAL_NM)]; extra = [("worst", EVAL_NM[:100]), ("bang", EVAL_NM[:100])]
    err = None
    if ctl == "LF": make = LoadFollowing
    elif ctl == "F": make = FallbackController
    elif ctl == "RL": make = lambda: pol("none", seed)
    elif ctl == "RL+Rstar_C posthoc": make = lambda: KindShielded(pol("none", seed), "rstar"); nm = nm + extra
    elif ctl == "RL+ff posthoc": make = lambda: KindShielded(pol("none", seed), "ff")
    elif ctl == "RL inloop Rstar_C": make = lambda: KindShielded(pol("rstar", seed), "rstar")
    elif ctl == "RL inloop ff": make = lambda: KindShielded(pol("ff", seed), "ff")
    elif ctl == "random+Rstar_C": make = lambda: KindShielded(RandomController(seed), "rstar"); nm = [(m, EVAL_NM) for m in ("ar1", "uniform", "bang", "worst")]
    elif ctl.startswith("robust MPC"):
        from experiments.sim.mpc import RobustMPC
        make = RobustMPC; nm = [("ar1", EVAL_MPC)]                           # cut (5): no extra worst/bang modes
    elif ctl == "Q2 tightness":
        agg = dict(n_states=0, testable=0, excluded_infeasible=0, excluded_floor=0, broke_decision=0, broke_descriptive=0, survived=[])
        for s in Q2_DAYS:
            q = q2_day(p, make_scenario(p, s, error_mode="worst"))
            for kk in ("n_states", "testable", "excluded_infeasible", "excluded_floor"): agg[kk] += q[kk]
            agg["broke_decision"] += q["broke"]["decision"]; agg["broke_descriptive"] += q["broke"]["descriptive"]; agg["survived"] += [(s,) + tuple(x) for x in q["survived"]]
        jobs.save_job(OUT, name, dict(cell=dict(kappa=k, eps_kw=e, d=d), days=Q2_DAYS, **agg), label=label, cell=dict(kappa=k, eps_kw=e, d=d)); return name, "q2"
    elif ctl.startswith("stress"):
        p = design.cell_params(1.0, 13, 6); days = list(range(250, 260)) if DRY else list(range(500, 600)); rows = []
        if "RL" in ctl:
            for s in design.PPO_SEEDS[:2 if DRY else 8]: rows += jobs.evaluate_rows(p, lambda s=s: KindShielded(PolicyController(os.path.join(tdir("none", 1.0, 13, 6, s), "policy.zip")), "rstar"), [("ar1", days), ("worst", days)], err_bound_kw=26.0)
        elif "random" in ctl:
            for s in design.RANDOM_SEEDS: rows += jobs.evaluate_rows(p, lambda s=s: KindShielded(RandomController(s), "rstar"), [("ar1", days), ("worst", days)], err_bound_kw=26.0)
        else: rows = jobs.evaluate_rows(p, lambda: KindShielded(GenOff(), "rstar"), [("ar1", days), ("worst", days)], err_bound_kw=26.0)
        jobs.save_job(OUT, name, dict(cell=dict(kappa=1.0, eps_kw=13, d=6), episodes=rows, n_A_gt_tau=int(sum(1 for x in rows if x["A"] > TAU_A))), label=label); return name, "stress"
    else: raise SystemExit("unknown controller " + ctl)
    ck = os.path.join(OUT, "partial", name + ".jsonl")                           # per-day checkpoint: a job longer than one session resumes by day
    rows = jobs.evaluate_rows(p, make, nm, ckpt=ck)
    jobs.save_job(OUT, name, dict(cell=dict(kappa=k, eps_kw=e, d=d), seed=seed, wall_s=time.time() - t0, episodes=rows,
                                  n_certified_with_A=int(sum(1 for x in rows if x["certified"] and x["A"] > TAU_A))), label=label, seed=seed, cell=dict(kappa=k, eps_kw=e, d=d))
    if os.path.exists(ck): os.remove(ck)                                          # job complete: the checkpoint is superseded by the job file
    return name, "evaluated"


def git(*a): return subprocess.run(["git", "-C", ROOT, *a], capture_output=True, text=True)


def commit(msg, push):
    """Commit results (OUT) and, with push, `git pull --rebase` then push; retried (5x, growing pause) on conflict or network error. Never raises:
    results stay on disk and in the local commit, the next session pushes them."""
    if DRY and not os.environ.get("SCORED_DRYRUN_COMMIT"): return
    rel = os.path.relpath(OUT, ROOT)
    git("add", rel); r = git("commit", "-m", msg + "\n\n" + os.environ.get("COMMIT_TRAILER", ""))
    if not push: return
    for k in range(5):
        pr = git("pull", "--rebase", "--autostash"); 
        if pr.returncode != 0:
            git("rebase", "--abort"); print("pull --rebase failed:", (pr.stderr or pr.stdout).strip()[:200], flush=True); time.sleep(5 * (k + 1)); continue
        ps = git("push")
        if ps.returncode == 0: print("pushed", flush=True); return
        print("push failed:", ps.stderr.strip()[:200], flush=True); time.sleep(5 * (k + 1))
    print("WARNING: push not completed; results are committed locally", flush=True)


def g2_status():
    try: return json.load(open(os.path.join(ROOT, ".lab", "gates.json")))["G2"]["status"]
    except Exception: return "unknown"


# estimated wall seconds per job (measured pilot: PPO 1.5M steps ~ 700-800 s per worker; MPC 20 days ~ 5,760 decisions x 0.35-0.95 s; evaluation of 700 days ~ 1-3 min)
EST = {"train_primary": 900, "train_secondary": 900, "eval_P3": 240}
def est(r):
    if DRY: return 5
    return 300 if r["controller"].startswith("robust MPC") else (600 if r["controller"].startswith("stress") else EST.get(r["phase"], 300))


def guards(a):
    if not a.confirmed_by_statistician: sys.exit("refusing: cuts (1)-(5) need statistician confirmation (--confirmed-by-statistician)")
    g = json.load(open(os.path.join(ROOT, ".lab", "gates.json")))
    if "approved" not in json.dumps(g.get("G1", g)).lower(): sys.exit("refusing: G1 not approved in .lab/gates.json")
    if git("diff", "--quiet", "HEAD", "--", "experiments", "analysis", "PROTOCOL.md").returncode != 0: sys.exit("refusing: code tree differs from HEAD (commit first; the scored-run commit is tagged)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--confirmed-by-statistician", action="store_true"); ap.add_argument("--commit-every", type=int, default=10)
    ap.add_argument("--push", action="store_true"); ap.add_argument("--plan", default=os.path.join(ROOT, "experiments", "plan_jobs.csv")); ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--max-wall-seconds", type=float, default=0, help="stop starting jobs that would not finish inside this box (0 = no box)")
    ap.add_argument("--grace-seconds", type=float, default=600, help="after the box, wait this long for running jobs, then abandon them (no .done marker)")
    a = ap.parse_args(); (None if DRY else guards(a)); os.makedirs(OUT, exist_ok=True)
    T0 = time.time(); box = a.max_wall_seconds
    rows = list(csv.DictReader(open(a.plan)))
    locked = [r for r in rows if r["phase"].startswith("eval_P4b")]
    print(f"P4b (held-out) jobs locked: {len(locked)} (G2 status: {g2_status()}); never run by this driver", flush=True)
    phases = [("train_primary",), ("train_secondary",), ("eval_P3",)]; n_done = 0; since = 0; ctx = mp.get_context("spawn"); stopped = False; abandoned = []
    def left(): return (box - (time.time() - T0)) if box else 1e9
    for ph in phases:
        if stopped: break
        todo = [r for r in rows if r["phase"] in ph and r["controller"] != "timing benchmark"]
        ex = cf.ProcessPoolExecutor(a.workers, mp_context=ctx); live = {}; it = iter(todo); more = True
        def top_up():
            global stopped
            while len(live) < a.workers:
                r = next(it, None)
                if r is None: return False
                if jobs_done(r): continue
                if box and est(r) > left(): stopped = True; return False          # would not finish inside the box: start nothing more
                live[ex.submit(run_job, r)] = r
            return True
        from experiments import jobs as _j
        def jobs_done(r): return _j.is_done(OUT, jname(r))
        more = top_up()
        while live:
            timeout = None
            if box:
                if left() <= 0: stopped = True
                timeout = max(1.0, left() + a.grace_seconds)
            done, _ = cf.wait(list(live), timeout=timeout, return_when=cf.FIRST_COMPLETED)
            if not done:                                                              # grace exhausted: abandon running jobs cleanly
                abandoned += [jname(r) for r in live.values()]
                for pr in list(ex._processes.values()): pr.kill()
                live.clear(); break
            for f in done:
                r = live.pop(f)
                try: name, st = f.result()
                except Exception as e: print("JOB FAILED", jname(r), repr(e)[:200], flush=True); continue
                n_done += 1; since += st != "skipped"; print(time.strftime("%H:%M:%S"), ph[0], n_done, name, st, flush=True)
                if since >= a.commit_every: commit(f"scored jobs: {n_done} done ({ph[0]})", a.push); since = 0
            if not stopped and more: more = top_up()
        ex.shutdown(wait=False, cancel_futures=True)
        commit(f"scored {ph[0]} {'stopped at time box' if stopped else 'complete'}", a.push); since = 0
    if abandoned: print("abandoned (no .done marker, will re-run):", abandoned, flush=True)
    if stopped: print(f"time box reached after {time.time()-T0:.0f}s; re-run to resume", flush=True); sys.exit(0)
    from experiments import jobs
    if not jobs.is_done(OUT, "timing_benchmark"):
        if DRY or left() < 900: print("timing benchmark deferred", flush=True); sys.exit(0)
        from experiments.timing import time_impls                                       # alone, idle host, days 700-709
        jobs.save_job(OUT, "timing_benchmark", time_impls(5, 10000, list(design.TIMING)), label="SCORED timing")
    commit("scored timing benchmark complete", a.push); print("ALL DONE", flush=True)
