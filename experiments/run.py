"""Run ONE cell end to end into results/pilot/ (DEVELOPMENT days only; labelled pilot, never a result). One JSON per job, each with
a provenance manifest, so work survives a workspace replacement (commit results/pilot/<cell>/ per job). Jobs already on disk are skipped.
Usage (torch venv):  /tmp/rlvenv/bin/python experiments/run.py [kappa eps_kw d] [--steps N] [--days N] [--mpc-days N]
Defaults: kappa 1.2, eps 53, d 2, 60,000 training steps (pilot length, not the 1.5M of PROTOCOL), eval days 250-259 (spare DEV)."""
import json, os, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import numpy as np
from experiments import design, provenance
from experiments.sim import LoadFollowing, FallbackController, RandomController, KindShielded, make_scenario
from experiments.sim.metrics import run_episode, certified_episode, q2_day, TAU_A

args = [a for a in sys.argv[1:] if not a.startswith("--")]
def opt(name, default): return type(default)(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default
KAPPA, EPS, D = (float(args[0]), float(args[1]), int(args[2])) if len(args) >= 3 else (1.2, 53.0, 2)
STEPS = opt("--steps", 60000); NDAYS = opt("--days", 10); MPC_DAYS = opt("--mpc-days", 3)
EVAL_DAYS = list(range(250, 250 + NDAYS)); assert max(EVAL_DAYS) < 300       # spare DEV days only
CELL = f"k{KAPPA}_e{int(EPS)}_d{D}"; OUTD = os.path.join(ROOT, "results", "pilot", CELL); os.makedirs(OUTD, exist_ok=True)
p = design.cell_params(KAPPA, EPS, D)


def done(name): return os.path.exists(os.path.join(OUTD, name + ".json"))
def save(name, obj):
    obj = dict(label="PILOT - development data only, not a result", cell=dict(kappa=KAPPA, eps_kw=EPS, d=D), job=name, **obj)
    obj["manifest"] = provenance.manifest(seed=obj.get("seed"), cell=obj["cell"]); json.dump(obj, open(os.path.join(OUTD, name + ".json"), "w"), indent=1, default=float)
    print("wrote", name, flush=True)


def evaluate(name, make, modes=("ar1",), days=EVAL_DAYS, seed=None):
    if done(name): return
    t0 = time.perf_counter(); rows = []
    for mode in modes:
        for s in days:
            scn = make_scenario(p, s, error_mode=mode); cert, _ = certified_episode(p, scn, 0.8 * p.batt_kwh)
            c = make(); r = run_episode(p, c, s, mode); uf = run_episode(p, FallbackController(), s, mode)["unserved_kwh"]
            rows.append(dict(day=s, mode=mode, certified=bool(cert), A=max(0.0, r["unserved_kwh"] - uf), U=r["unserved_kwh"], U_F=uf, fuel=r["fuel_l"], fuel_adj=r["fuel_adj_l"],
                             starts=r["starts"], interventions=r["interventions"], c_blocked=r["c_blocked"], cannot_certify=r["cannot_certify"], ctl_s=r["controller_time_s"]))
            if hasattr(c, "stats"): rows[-1]["mpc"] = dict(c.stats)
    save(name, dict(seed=seed, wall_s=time.perf_counter() - t0, days=len(days), episodes=rows,
                    n_certified_with_A=int(sum(1 for r in rows if r["certified"] and r["A"] > TAU_A))))


if __name__ == "__main__":
    from experiments.train import train
    from experiments.rl_eval import PolicyController
    from experiments.sim.mpc import RobustMPC
    kinds = [("none", "unshielded")] + [("rstar", "inloop_rstar")] * (KAPPA >= 1.0) + [("ff", "inloop_ff")] * (KAPPA == 1.2)
    pols = {}
    for kind, tag in dict.fromkeys(kinds).items() if False else kinds:
        d = os.path.join(OUTD, "train_" + tag)
        if not done("train_" + tag):
            log = train(KAPPA, EPS, D, 11, kind, STEPS, d); log["steps_note"] = "pilot length"; save("train_" + tag, dict(seed=11, train=log))
        pols[tag] = os.path.join(d, "policy.zip")
    evaluate("eval_LF", LoadFollowing); evaluate("eval_F", FallbackController)
    pol = lambda: PolicyController(pols["unshielded"])
    evaluate("eval_RL", pol, seed=11)
    evaluate("eval_RL_rstar_posthoc", lambda: KindShielded(pol(), "rstar"), modes=("ar1", "worst", "bang"), seed=11)
    if KAPPA == 1.2: evaluate("eval_RL_ff_posthoc", lambda: KindShielded(pol(), "ff"), seed=11)
    if "inloop_rstar" in pols: evaluate("eval_RL_inloop_rstar", lambda: KindShielded(PolicyController(pols["inloop_rstar"]), "rstar"), seed=11)
    if "inloop_ff" in pols: evaluate("eval_RL_inloop_ff", lambda: KindShielded(PolicyController(pols["inloop_ff"]), "ff"), seed=11)
    for rs in (21, 22): evaluate(f"eval_random_rstar_{rs}", lambda rs=rs: KindShielded(RandomController(rs), "rstar"), modes=("ar1", "uniform", "bang", "worst"), seed=rs)
    evaluate("eval_MPC", lambda: RobustMPC(), days=EVAL_DAYS[:MPC_DAYS])
    if not done("q2"):
        agg = dict(n_states=0, testable=0, excluded_infeasible=0, excluded_floor=0, broke_decision=0, broke_descriptive=0)
        for s in EVAL_DAYS[:3]:
            q = q2_day(p, make_scenario(p, s, error_mode="worst"))
            for k in ("n_states", "testable", "excluded_infeasible", "excluded_floor"): agg[k] += q[k]
            agg["broke_decision"] += q["broke"]["decision"]; agg["broke_descriptive"] += q["broke"]["descriptive"]
        save("q2", dict(days=EVAL_DAYS[:3], **agg))
