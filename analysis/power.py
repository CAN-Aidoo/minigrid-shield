"""Design calibration, compute budget and power/precision for PROTOCOL.md sections 3-5.

Statistician role (same instance as protocol-architect); independent statistician review 2026-12-08 added sensitivity().
PILOT / DESIGN ONLY: reads calibration scenario seeds 300-399 (DEV namespace) and experiments/pilot_logs/*.json.
Never reads or generates heldout/ seeds (>= 1_000_000), never writes results/. No controller outcome on evaluation or
held-out days is computed here.

Usage (from the repo root):  python3 -I analysis/power.py [calibrate|budget|power|shieldcheck|sensitivity|mpc_days|dp3|all]  (default: all)
Writes analysis/design_calibration.json (calibrate) and prints every number quoted in POWER.md / PROTOCOL.md.
Runtime on the 2-vCPU workspace (MEASURED 2026-12-08): all about 1 min plus about 1 min for sensitivity.
"""
import json, math, os, sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

# ---------------------------------------------------------------- frozen design constants (PROTOCOL.md section 3-4)
CAL_SEEDS = list(range(300, 400))          # calibration days (DEV namespace); disjoint from every other set
KAPPA_SCAN = [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.2]
KAPPA_HIGH = [1.2, 1.0]                    # fixed by argument in PROTOCOL 4.1; conditions verified below
D_LEVELS = [2, 6]                          # 10 and 30 minutes
N_SEEDS_UNSHIELDED = 8                     # PPO seeds 11-18: unshielded policies (primary Q3 uses these with post-hoc shields)
N_SEEDS_INLOOP = 5                         # PPO seeds 11-15: shield-in-the-loop policies (secondary), kappa in INLOOP_KAPPAS
INLOOP_KAPPAS = [1.2, 1.0]                 # in-loop R*; in-loop ff only where ff is not identical to the fallback
STEPS = 1_500_000
N_EVAL_DAYS = 100
N_HELDOUT_DAYS = 100
N_Q2_DAYS = 20                             # per stage (P3 and P4b)
Q2_TIME_STRIDE = 3                         # every 3rd step = every 15 min
STEP_STRIDE_DIAG = 3                       # reserve diagnostic sampled every 3rd step
FUEL_ADJ = 0.25 / 0.95                     # L per kWh of stored energy: generator slope a / eta_c (params.py defaults)
OUT = os.path.join(ROOT, "analysis", "design_calibration.json")


def _sim():
    from experiments.sim import MinigridParams, make_scenario, simulate, LoadFollowing, FallbackController
    from experiments.sim.reserve import reserve_required, shield_action
    return MinigridParams, make_scenario, simulate, LoadFollowing, FallbackController, reserve_required, shield_action


# ---------------------------------------------------------------- calibration
def eps_anchors(p0, make_scenario):
    """Day-ahead persistence of net load (same 5-min step, previous day) on 2-day calibration scenarios.
    eps_low = ceil(q95 |e|) on steps with zero PV (night, load-only error); eps_real = ceil(q95 |e|) on all steps;
    eps_mid = ceil((eps_low + eps_real) / 2). Units kW (load peak 100 kW, so kW = % of load peak)."""
    allerr, nighterr, per_day_cov = [], [], []
    for s in CAL_SEEDS:
        sc = make_scenario(p0, s, n_days=2, error_mode="none")
        tgt, fc = sc.net[288:576], sc.net[0:288]
        e = np.abs(tgt - fc)
        allerr.append(e); nighterr.append(e[sc.pv[288:576] == 0.0])
    A, N = np.concatenate(allerr), np.concatenate(nighterr)
    lo = float(math.ceil(np.quantile(N, 0.95))); real = float(math.ceil(np.quantile(A, 0.95)))
    mid = float(math.ceil((lo + real) / 2))
    cov = {}
    for name, eps in (("eps_low", lo), ("eps_mid", mid), ("eps_real", real)):
        days_inside = np.mean([np.all(e <= eps) for e in allerr])
        cov[name] = dict(step_coverage=float(np.mean(A <= eps)), day_coverage=float(days_inside))
    return dict(eps_levels_kw=[0.0, lo, mid, real], n_steps_all=int(A.size), n_steps_night=int(N.size),
                q95_all=float(np.quantile(A, 0.95)), q95_night=float(np.quantile(N, 0.95)),
                q99_all=float(np.quantile(A, 0.99)), max_all=float(A.max()), coverage_on_calibration=cov)


def history_bounds(p0, make_scenario):
    """Forecast-free (Nekoei-style) bound inputs from the calibration days (1-day scenarios, true net load):
    N_max = highest net load level, r_max = fastest one-step rise."""
    nets = [make_scenario(p0, s, n_days=1, error_mode="none").net[:288] for s in CAL_SEEDS]
    X = np.concatenate(nets); R = np.concatenate([np.diff(n) for n in nets])
    return dict(N_max_kw=float(X.max()), r_max_kw_per_step=float(R.max()), N_min_kw=float(X.min()))


def ff_ub(n_last, H, N_max, r_max):
    k = np.arange(H)
    return np.minimum(N_max, n_last + (k + 1) * r_max)


def reserve_diag(MinigridParams, make_scenario, reserve_required, eps_levels, hb):
    p0 = MinigridParams()
    rows = []
    for kappa in KAPPA_SCAN:
        for d in D_LEVELS:
            for eps in eps_levels:
                p = p0.but(kappa=kappa, d_steps=d, eps_frac=eps / p0.load_peak_kw)
                dmax, inf_day, Rall, Rff_all, ff_inf = [], [], [], [], []
                for s in CAL_SEEDS:
                    sc = make_scenario(p, s, n_days=1, error_mode="ar1")
                    rs = []; inf = False
                    for t in range(0, 288, STEP_STRIDE_DIAG):
                        r, f = reserve_required(p, sc.ub[t:], d, 288); rs.append(r); inf = inf or f
                        if eps == eps_levels[0]:          # ff reserve does not depend on eps; compute once per (kappa, d)
                            n_last = sc.net[t - 1] if t > 0 else sc.net[0]
                            rf, ff = reserve_required(p, ff_ub(n_last, 288, hb["N_max_kw"], hb["r_max_kw_per_step"]), d, 288)
                            Rff_all.append(rf); ff_inf.append(ff)
                    rs = np.array(rs); dmax.append(rs.max() / p.soc_max); inf_day.append(inf); Rall.append(rs)
                R = np.concatenate(Rall)
                row = dict(kappa=kappa, d=d, eps_kw=eps, median_daily_max_R_over_socmax=float(np.median(dmax)),
                           infeasible_day_frac=float(np.mean(inf_day)), median_R_kwh=float(np.median(R)),
                           feasible_day_frac=float(1 - np.mean(inf_day)))
                if Rff_all:
                    row.update(median_Rff_kwh=float(np.median(Rff_all)), ff_infeasible_step_frac=float(np.mean(ff_inf)))
                rows.append(row)
    # copy ff columns to all eps rows of the same (kappa, d)
    for r in rows:
        src = next(x for x in rows if x["kappa"] == r["kappa"] and x["d"] == r["d"] and "median_Rff_kwh" in x)
        r["median_Rff_kwh"] = src["median_Rff_kwh"]; r["ff_infeasible_step_frac"] = src["ff_infeasible_step_frac"]
    return rows


def select_kappa_u(rows, eps_levels):
    """Rule fixed in PROTOCOL 4.1: largest kappa < 1 in the scan such that at eps_low and d = 6 the median daily maximum of
    R*/soc_max is >= 0.8 (reserve takes >= 75% of the usable band on a typical day) AND at eps = 0 R* is infeasible on
    <= 10% of calibration days for both d (so certified days exist for Q1)."""
    lo = eps_levels[1]; ok = []
    for kappa in [k for k in KAPPA_SCAN if k < 1.0]:
        a = next(r for r in rows if r["kappa"] == kappa and r["d"] == 6 and r["eps_kw"] == lo)
        b = [r for r in rows if r["kappa"] == kappa and r["eps_kw"] == 0.0]
        if a["median_daily_max_R_over_socmax"] >= 0.8 and all(x["infeasible_day_frac"] <= 0.10 for x in b):
            ok.append(kappa)
    return max(ok) if ok else None


def eligibility(rows, kappas, eps_levels):
    """Clause-3 eligibility (PROTOCOL 5.3): (kappa, eps) is eligible if, for both d, R* is feasible on >= 50% of calibration
    days and the median R* <= the median forecast-free reserve (soc_max when infeasible)."""
    out = {}
    for k in kappas:
        for e in eps_levels:
            rs = [r for r in rows if r["kappa"] == k and r["eps_kw"] == e]
            out[f"{k}|{e}"] = bool(all(r["feasible_day_frac"] >= 0.5 and r["median_R_kwh"] <= r["median_Rff_kwh"] + 1e-9 for r in rs))
    return out


class _FFShield:
    """Forecast-free shield on a base controller (closed-form equivalent of the rollout; PILOT planning use only)."""
    def __init__(self, inner, hb): self.inner = inner; self.hb = hb; self.name = inner.name + "+ff"; self.last_level = 0
    def reset(self, env): self.inner.reset(env)
    def act(self, env):
        a = self.inner.act(env); t = env.t
        n_last = env.scn.net[t - 1] if t > 0 else env.scn.net[0]
        ub = ff_ub(n_last, 289, self.hb["N_max_kw"], self.hb["r_max_kw_per_step"])
        from experiments.sim.reserve import shield_action
        a2, lvl, _ = shield_action(env.p, env.soc, env.gen_on, env.rem, ub, a, H=288); self.last_level = lvl
        return a2


def lf_planning(MinigridParams, simulate, LoadFollowing, eps_levels, hb):
    """Planning scale numbers on calibration days: LF adjusted daily fuel (mean, SD) per high kappa at d = 6, eps_low;
    and the day-level SD (ONLY the SD) of the paired daily contrast F(LF + R*) - F(LF + ff) at kappa 1.2, d 6, eps_low."""
    from experiments.sim import ShieldedController
    p0 = MinigridParams(); lo = eps_levels[1]; out = {}
    adj = lambda r, p: r["fuel_l"] + FUEL_ADJ * (0.8 * p.batt_kwh - r["soc_end"])
    for kappa in KAPPA_HIGH:
        p = p0.but(kappa=kappa, d_steps=6, eps_frac=lo / 100.0)
        f = np.array([adj(simulate(p, LoadFollowing(), s), p) for s in CAL_SEEDS])
        out[f"LF_kappa{kappa}"] = dict(mean_l_per_day=float(f.mean()), sd_l_per_day=float(f.std(ddof=1)))
    p = p0.but(kappa=1.2, d_steps=6, eps_frac=lo / 100.0)
    diff = np.array([adj(simulate(p, ShieldedController(LoadFollowing()), s), p) -
                     adj(simulate(p, _FFShield(LoadFollowing(), hb), s), p) for s in CAL_SEEDS])
    out["paired_day_sd_l_shield_contrast_proxy"] = float(diff.std(ddof=1))   # mean deliberately not reported
    return out


def calibrate():
    MinigridParams, make_scenario, simulate, LoadFollowing, FallbackController, reserve_required, _ = _sim()
    p0 = MinigridParams()
    anchors = eps_anchors(p0, make_scenario); eps = anchors["eps_levels_kw"]
    hb = history_bounds(p0, make_scenario)
    rows = reserve_diag(MinigridParams, make_scenario, reserve_required, eps, hb)
    ku = select_kappa_u(rows, eps)
    kappas = KAPPA_HIGH + ([ku] if ku is not None else [])
    elig = eligibility(rows, kappas, eps)
    ff_trivial = {str(k): all(r["ff_infeasible_step_frac"] == 1.0 for r in rows if r["kappa"] == k) for k in kappas}
    checks = {
        "kappa1.2_ff_feasible_all_steps": all(r["ff_infeasible_step_frac"] == 0.0 for r in rows if r["kappa"] == 1.2),
        "kappa1.0_ff_infeasible_all_steps": all(r["ff_infeasible_step_frac"] == 1.0 for r in rows if r["kappa"] == 1.0),
        "kappa1.0_Rstar_feasible_majority_at_eps_le_mid": all(r["feasible_day_frac"] >= 0.5 for r in rows
                                                              if r["kappa"] == 1.0 and r["eps_kw"] <= eps[2]),
    }
    plan = lf_planning(MinigridParams, simulate, LoadFollowing, eps, hb)
    res = dict(label="DESIGN CALIBRATION - calibration days 300-399 (DEV namespace), not a result",
               calibration_seeds="300-399", anchors=anchors, history_bounds=hb, kappa_u=ku, kappa_levels=kappas,
               d_levels=D_LEVELS, clause3_eligible=elig, ff_trivial_by_kappa=ff_trivial, kappa_high_checks=checks,
               planning=plan, reserve_rows=rows)
    # Frozen at G1 (V18 reads it): never overwrite. A re-run writes a sibling file and reports any difference (review 2026-12-08).
    target = OUT if not os.path.exists(OUT) else OUT.replace(".json", "_rerun.json")
    json.dump(res, open(target, "w"), indent=1)
    if target != OUT:
        frozen = json.load(open(OUT)); diffs = []
        def _walk(x, y, path=""):
            if isinstance(x, dict):
                for k in x: _walk(x[k], y.get(k) if isinstance(y, dict) else None, path + "." + k)
            elif isinstance(x, list):
                for i, (u, v) in enumerate(zip(x, y or [])): _walk(u, v, path + "[%d]" % i)
            elif x != y: diffs.append("%s: frozen %r, re-run %r" % (path, x, y))
        _walk(frozen, json.loads(json.dumps(res)))
        print("design_calibration.json is frozen; re-run written to %s; differences: %s" % (os.path.basename(target), diffs or "none"))
    print("== calibrate ==")
    print("eps levels (kW):", eps, "| q95 night", round(anchors["q95_night"], 2), "q95 all", round(anchors["q95_all"], 2),
          "| coverage", json.dumps(anchors["coverage_on_calibration"]))
    print("history: N_max %.2f kW, r_max %.2f kW/step, N_min %.2f kW" % (hb["N_max_kw"], hb["r_max_kw_per_step"], hb["N_min_kw"]))
    print("kappa | d | eps | median daily max R*/soc_max | infeasible-day frac | median R* | median R*_ff | ff infeasible-step frac")
    for r in rows:
        print("%4.1f | %d | %5.1f | %.2f | %.2f | %6.1f | %6.1f | %.2f" % (r["kappa"], r["d"], r["eps_kw"],
              r["median_daily_max_R_over_socmax"], r["infeasible_day_frac"], r["median_R_kwh"], r["median_Rff_kwh"],
              r["ff_infeasible_step_frac"]))
    print("kappa_u =", ku, "| kappa levels:", kappas, "| high-kappa checks:", checks)
    print("clause-3 eligible (kappa|eps):", {k: v for k, v in elig.items()})
    print("RL+ff identical to fallback (ff infeasible at every sampled step):", ff_trivial)
    print("planning:", json.dumps(plan))
    return res


# ---------------------------------------------------------------- compute budget
def budget(cal=None, eval_days_non_mpc=None, quiet=False):
    L = lambda f: json.load(open(os.path.join(ROOT, "experiments", "pilot_logs", f + ".json")))
    r_un = L("ppo_unshielded_1p5M")["steps_per_s"]; r_rs = L("ppo_shielded_100k")["steps_per_s"]; mb = L("microbench")
    r_ff_lit = 1.0 / (1.0 / r_un + mb["rollout_shield_H288_per_call_ms"] / 1e3)
    r_ff_fast = r_rs                                   # closed-form-equivalent implementation of the same rollout decisions
    milp_s = mb["lp_H72_median_ms"] / 1e3 * 5.0        # MILP planning factor 5x over the LP relaxation (UNVERIFIED)
    n_eps, n_d = 4, len(D_LEVELS)
    kappas = cal["kappa_levels"] if cal else [1.2, 1.0, 0.5]
    ff_triv = cal["ff_trivial_by_kappa"] if cal else {"1.2": False, "1.0": True, "0.5": True}
    cells = n_eps * n_d * len(kappas)
    inloop_cells = n_eps * n_d * len([k for k in kappas if k in INLOOP_KAPPAS])
    ff_cells = n_eps * n_d * len([k for k in kappas if k in INLOOP_KAPPAS and not ff_triv[str(k)]])
    ff_post_cells = n_eps * n_d * len([k for k in kappas if not ff_triv[str(k)]])
    days = N_EVAL_DAYS + N_HELDOUT_DAYS; spd = 288
    days_ev = 2 * eval_days_non_mpc if eval_days_non_mpc else days   # review sensitivity: more days for non-MPC controllers
    ep = days_ev * spd
    train = {"unshielded": cells * N_SEEDS_UNSHIELDED * STEPS / r_un,
             "Rstar_in_loop": inloop_cells * N_SEEDS_INLOOP * STEPS / r_rs,
             "ff_in_loop_literal": ff_cells * N_SEEDS_INLOOP * STEPS / r_ff_lit}
    ev = cells * N_SEEDS_UNSHIELDED * ep * (1 / r_un + 1 / r_rs) \
        + ff_post_cells * N_SEEDS_UNSHIELDED * ep / r_ff_lit \
        + inloop_cells * N_SEEDS_INLOOP * ep / r_rs + ff_cells * N_SEEDS_INLOOP * ep / r_ff_lit
    mpc = cells * days * spd * milp_s
    q1_random = 5 * cells * days_ev * 4 * spd / 11803.0
    q2 = cells * 2 * N_Q2_DAYS * (spd // Q2_TIME_STRIDE) * 3 * 2 * 1.05e-3
    misc = 3600.0                                      # validation suite, timing benchmark, stress cell, analysis
    rerun = 0.10 * sum(train.values())
    tot = sum(train.values()) + ev + mpc + q1_random + q2 + misc + rerun
    ff_train = ff_cells * N_SEEDS_INLOOP * STEPS                       # rerun allowance (x1.1) applies to training only
    ff_eval = (ff_post_cells * N_SEEDS_UNSHIELDED + ff_cells * N_SEEDS_INLOOP) * ep
    tot_fast = tot + (1.1 * ff_train + ff_eval) * (1 / r_ff_fast - 1 / r_ff_lit)   # review fix 2026-12-08 (was 1.1 x eval too)
    cap = 3 * 86400 * 2.0
    out = dict(cells=cells, inloop_Rstar_cells=inloop_cells, ff_inloop_cells=ff_cells, ff_posthoc_cells=ff_post_cells, rates_steps_per_s=dict(unshielded=r_un, Rstar=r_rs, ff_literal=r_ff_lit),
               train_cpu_s=train, eval_cpu_s=ev, mpc_cpu_s=mpc, q1_random_cpu_s=q1_random, q2_cpu_s=q2, misc_cpu_s=misc,
               rerun_allowance_cpu_s=rerun, total_cpu_s=tot, total_wall_days=tot / 2.0 / 86400,
               total_wall_days_if_ff_fast=tot_fast / 2.0 / 86400, cap_cpu_s=cap, slack_frac=1 - tot / cap)
    if quiet:
        return out
    print("== budget == (cpu-seconds from pilot rates; wall = cpu / 2, measured 2.0x scaling)")
    for k, v in out.items():
        print(" ", k, "=", (round(v, 3) if isinstance(v, float) else {a: round(b, 1) for a, b in v.items()} if isinstance(v, dict) else v))
    return out


# ---------------------------------------------------------------- power / precision
def q1_q2_bounds(cal):
    """Zero-failure (rule-of-three-type) exact 95% upper bound on the per-unit failure probability: 1 - 0.05**(1/n)."""
    rows = cal["reserve_rows"]
    ub = lambda n: 1 - 0.05 ** (1.0 / n) if n > 0 else float("nan")
    out = {}
    # expected certified share per cell from calibration (feasible days; soc0 >= R*_0 not modelled: upper estimate)
    cert = [r["feasible_day_frac"] for r in rows if r["kappa"] in cal["kappa_levels"]]
    per_stage = {}
    for stage, nd in (("eval", N_EVAL_DAYS), ("heldout", N_HELDOUT_DAYS)):
        # R*-shielded episodes per certified cell-day: 8 post-hoc RL + 5 in-loop RL (kappa >= 1.0 only)
        # + 5 random policies x 4 error modes + 1 robust MPC (R* safety net)
        n_ep = sum(r["feasible_day_frac"] * nd * (8 + (5 if r["kappa"] in INLOOP_KAPPAS else 0) + 20 + 1)
                   for r in rows if r["kappa"] in cal["kappa_levels"])
        n_cell_days = sum(c * nd for c in cert)
        per_stage[stage] = dict(expected_certified_episodes=n_ep, expected_certified_cell_days=n_cell_days,
                                upper95_per_episode=ub(n_ep), upper95_per_cell_day=ub(n_cell_days),
                                upper95_per_day_cluster=ub(nd))
    out["Q1"] = per_stage
    # Q2 states: feasible share approximated by the feasible-day fraction (upper estimate; floor states excluded later)
    n_states_cell = N_Q2_DAYS * (288 // Q2_TIME_STRIDE) * 3
    n_q2 = sum(c * n_states_cell for c in cert)
    out["Q2"] = dict(states_per_cell=n_states_cell, expected_testable_states_per_stage=n_q2, upper95_per_state=ub(n_q2))
    return out


def q3_mc(lf_mean, s_frac, cv_seed, cv_c, n_seeds, true_dG, n_d=2, day_sd=0.0, reps=400, boot=1000, alpha_level=1 - 0.05 / 6,
          margin=0.10, rng=None):
    """Monte Carlo of the pre-registered Q3 primary estimator (post-hoc shields on the same unshielded policies).
    Units i = (seed, d), n = n_seeds * n_d. Per unit: F_RL,i = LF - S + seed effect (SD cv_seed*LF);
    contrast c_i = F_R*,i - F_ff,i = true_dG * S + policy effect (SD cv_c*LF) + day noise (SD day_sd / sqrt(100)).
    dG_hat = mean(c) / (LF - mean(F_RL)); percentile bootstrap over units (paired), level alpha_level (Bonferroni for 6)."""
    rng = rng or np.random.default_rng(20261208)
    n = n_seeds * n_d; S = s_frac * lf_mean
    F_rl = lf_mean - S + rng.normal(0, cv_seed * lf_mean, (reps, n))
    c = true_dG * S + rng.normal(0, cv_c * lf_mean, (reps, n)) + rng.normal(0, day_sd / math.sqrt(N_EVAL_DAYS), (reps, n))
    idx = rng.integers(0, n, (reps, boot, n))
    cb = np.take_along_axis(np.repeat(c[:, None, :], boot, 1), idx, 2).mean(2)
    fb = np.take_along_axis(np.repeat(F_rl[:, None, :], boot, 1), idx, 2).mean(2)
    den = lf_mean - fb
    gb = np.where(den > 0, cb / np.where(den > 0, den, 1), np.nan)
    a = (1 - alpha_level) / 2
    lo = np.nanquantile(gb, a, axis=1); hi = np.nanquantile(gb, 1 - a, axis=1)
    est = c.mean(1) / (lf_mean - F_rl.mean(1))
    return dict(halfwidth_pp=float(np.median((hi - lo) / 2) * 100),
                p_support=float(np.mean(hi < 0)),                         # forecast conditioning pays (dG < 0)
                p_refute=float(np.mean((lo > 0) & (est > margin))),       # clause 3
                p_within_margin=float(np.mean(hi < margin)))


def power(cal):
    print("== power ==")
    b = q1_q2_bounds(cal)
    for st, v in b["Q1"].items():
        print("Q1 %s: expected certified episodes %.0f, cell-days %.0f; 95%% upper bound if zero failures: per episode %.2e, "
              "per cell-day %.2e, per day %.3f" % (st, v["expected_certified_episodes"], v["expected_certified_cell_days"],
                                                    v["upper95_per_episode"], v["upper95_per_cell_day"], v["upper95_per_day_cluster"]))
    print("Q2: states per cell %d; expected testable states per stage %.0f; 95%% upper bound on non-breaking share %.2e" %
          (b["Q2"]["states_per_cell"], b["Q2"]["expected_testable_states_per_stage"], b["Q2"]["upper95_per_state"]))
    lf = cal["planning"]["LF_kappa1.2"]["mean_l_per_day"]; dsd = cal["planning"]["paired_day_sd_l_shield_contrast_proxy"]
    print("Q3 Monte Carlo (planning): LF %.1f L/day (MEASURED, kappa 1.2), paired day SD %.2f L (MEASURED proxy); "
          "S, cv_seed, cv_c ASSUMED; Bonferroni level for 6 tests; 400 reps x 1000 bootstrap" % (lf, dsd))
    rng = np.random.default_rng(20261208); table = []
    print("n_seeds | S/LF | cv_seed | cv_c | halfwidth pp | P(support | dG=-0.10) | P(refute | dG=0) | P(refute | dG=+0.20) | P(within margin | dG=0)")
    for n_seeds in (5, 8, 10):
        for s_frac in (0.05, 0.10, 0.20):
            for cv_seed in (0.02, 0.05):
                for cv_c in (0.005, 0.01, 0.02):
                    r_neg = q3_mc(lf, s_frac, cv_seed, cv_c, n_seeds, -0.10, day_sd=dsd, rng=rng)
                    r_0 = q3_mc(lf, s_frac, cv_seed, cv_c, n_seeds, 0.0, day_sd=dsd, rng=rng)
                    r_pos = q3_mc(lf, s_frac, cv_seed, cv_c, n_seeds, 0.20, day_sd=dsd, rng=rng)
                    row = (n_seeds, s_frac, cv_seed, cv_c, r_neg["halfwidth_pp"], r_neg["p_support"], r_0["p_refute"],
                           r_pos["p_refute"], r_0["p_within_margin"])
                    table.append(row)
                    print("%d | %.2f | %.2f | %.3f | %5.1f | %.2f | %.3f | %.2f | %.2f" % row)
    return dict(bounds=b, q3_table=table)


# ---------------------------------------------------------------- independent statistician review (2026-12-08): sensitivity
def q3_mc_crossed(lf_mean, s_frac, cv_seed, cv_c, n_seeds, true_dG, day_sd, n_days=N_EVAL_DAYS, n_d=2, reps=400, boot=1000,
                  alpha_level=1 - 0.05 / 6, margin=0.10, seed=20261208):
    """Like q3_mc, but the day component of the shield contrast is SHARED by all policies (the same evaluation days are used
    for every policy; worst case: the whole measured paired day SD is a day main effect), and the bootstrap is the
    pre-registered two-way one (resample policies and days independently, same day indices for every policy).
    In q3_mc the day noise is drawn independently per unit, which shrinks it by 1/sqrt(16) and overstates power."""
    rng = np.random.default_rng(seed)
    n = n_seeds * n_d; S = s_frac * lf_mean; a = (1 - alpha_level) / 2
    sup = ref = wm = 0; hw = []
    for _ in range(reps):
        F_rl = lf_mean - S + rng.normal(0, cv_seed * lf_mean, n)
        b = rng.normal(0, day_sd, n_days)                                   # shared day effects of the contrast
        c = true_dG * S + rng.normal(0, cv_c * lf_mean, n) + b.mean()
        iu = rng.integers(0, n, (boot, n)); idd = rng.integers(0, n_days, (boot, n_days))
        cb = c[iu].mean(1) - b.mean() + b[idd].mean(1); den = lf_mean - F_rl[iu].mean(1)
        g = np.where(den > 0, cb / np.where(den > 0, den, 1), 1e12)        # non-positive denominator -> "+inf" (finite sentinel so
        #                                                                 quantile interpolation never yields NaN; review G1 fix)
        lo, hi = np.quantile(g, a), np.quantile(g, 1 - a); est = c.mean() / (lf_mean - F_rl.mean())
        sup += hi < 0; ref += (lo > 0) & (est > margin); wm += hi < margin; hw.append((hi - lo) / 2)
    return dict(halfwidth_pp=float(np.median(hw)) * 100, p_support=sup / reps, p_refute=ref / reps, p_within_margin=wm / reps)


def sensitivity(cal):
    """Review checks: (1) shared-day (crossed) Monte Carlo vs the independent-day one at the central assumptions;
    (2) number of evaluation days per stage; (3) family of 8 tests (if the two kappa 0.5 eligible cells join clause 3);
    (4) per-day zero-failure bounds for Q1/Q2 at the planned day counts; (5) budget with more evaluation days."""
    print("== sensitivity (independent statistician review) ==")
    lf = cal["planning"]["LF_kappa1.2"]["mean_l_per_day"]; dsd = cal["planning"]["paired_day_sd_l_shield_contrast_proxy"]
    print("Q3 crossed-day MC: S/LF 0.10, cv_c 0.01, 8 seeds; whole paired day SD %.2f L treated as shared (worst case)" % dsd)
    print("tests | eval days | cv_seed | halfwidth pp | P(support | dG=-0.10) | P(refute | dG=0) | P(within margin | dG=0)")
    for tests in (6, 8):
        for nd in ((100, 200, 300, 400) if tests == 6 else (100, 300)):
            for cv_seed in (0.02, 0.05):
                r1 = q3_mc_crossed(lf, 0.10, cv_seed, 0.01, 8, -0.10, dsd, n_days=nd, alpha_level=1 - 0.05 / tests)
                r0 = q3_mc_crossed(lf, 0.10, cv_seed, 0.01, 8, 0.0, dsd, n_days=nd, alpha_level=1 - 0.05 / tests, seed=20261209)
                print("%d | %d | %.2f | %5.1f | %.2f | %.3f | %.2f" % (tests, nd, cv_seed, r1["halfwidth_pp"], r1["p_support"],
                                                                     r0["p_refute"], r0["p_within_margin"]))
    r = q3_mc_crossed(lf, 0.10, 0.05, 0.01, 8, -0.10, dsd / math.sqrt(2), n_days=100)
    print("half of the day variance shared, 100 days, cv_seed 0.05: halfwidth %.1f pp, P(support) %.2f" % (r["halfwidth_pp"], r["p_support"]))
    ub = lambda n: 1 - 0.05 ** (1.0 / n)
    print("zero-failure exact 95%% upper bound per distinct day: 20 -> %.3f, 40 -> %.3f, 100 -> %.4f, 200 -> %.4f, 300 -> %.4f, 600 -> %.4f"
          % (ub(20), ub(40), ub(100), ub(200), ub(300), ub(600)))
    # G1 adopted design (D3, D5): clause-3 family = kappa 1.2 x eps {0, 13, 53, 92}, 4 tests, Bonferroni 1 - 0.05/4 = 98.75%
    print("G1 adopted family: 4 tests, level %.4f; P(refute | dG=+0.20) added; familywise false refutation <= 4 x per-cell" % (1 - 0.05 / 4))
    print("tests | eval days | cv_seed | halfwidth pp | P(support | dG=-0.10) | P(refute | dG=0) | P(within margin | dG=0) | P(refute | dG=+0.20)")
    for nd in (100, 300):
        for cv_seed in (0.02, 0.05):
            lv = 1 - 0.05 / 4
            r1 = q3_mc_crossed(lf, 0.10, cv_seed, 0.01, 8, -0.10, dsd, n_days=nd, alpha_level=lv)
            r0 = q3_mc_crossed(lf, 0.10, cv_seed, 0.01, 8, 0.0, dsd, n_days=nd, alpha_level=lv, seed=20261209)
            r2 = q3_mc_crossed(lf, 0.10, cv_seed, 0.01, 8, 0.20, dsd, n_days=nd, alpha_level=lv, seed=20261210)
            print("4 | %d | %.2f | %5.1f | %.2f | %.3f | %.2f | %.2f" % (nd, cv_seed, r1["halfwidth_pp"], r1["p_support"],
                                                                      r0["p_refute"], r0["p_within_margin"], r2["p_refute"]))
    for cv_c in (0.005, 0.02):
        r1 = q3_mc_crossed(lf, 0.10, 0.05, cv_c, 8, -0.10, dsd, n_days=300, alpha_level=1 - 0.05 / 4)
        r0 = q3_mc_crossed(lf, 0.10, 0.05, cv_c, 8, 0.0, dsd, n_days=300, alpha_level=1 - 0.05 / 4, seed=20261209)
        print("4 tests, 300 days, cv_seed 0.05, cv_c %.3f: P(support) %.2f, P(refute | dG=0) %.3f" % (cv_c, r1["p_support"], r0["p_refute"]))
    for s_frac in (0.05, 0.20):
        r1 = q3_mc_crossed(lf, s_frac, 0.05, 0.01, 8, -0.10, dsd, n_days=300, alpha_level=1 - 0.05 / 4)
        r0 = q3_mc_crossed(lf, s_frac, 0.05, 0.01, 8, 0.0, dsd, n_days=300, alpha_level=1 - 0.05 / 4, seed=20261209)
        print("4 tests, 300 days, cv_seed 0.05, S/LF %.2f: P(support) %.2f, P(refute | dG=0) %.3f" % (s_frac, r1["p_support"], r0["p_refute"]))
    for nd in (300,):
        b = budget(cal, eval_days_non_mpc=nd, quiet=True)
        print("budget if every non-MPC evaluation uses %d days per stage (MPC stays at 100): total %.0f cpu-s = %.2f days wall, "
              "slack %.3f (cap 3 days); %.2f days if ff uses the fast equivalent" % (nd, b["total_cpu_s"], b["total_wall_days"],
                                                                                  b["slack_frac"], b["total_wall_days_if_ff_fast"]))


# ---------------------------------------------------------------- deviation DP1/DP2 confirmation (2026-12-08): MPC days
def g_mpc_halfwidth(lf_mean, s_frac, cv_seed, day_sd, n_days, n_seeds=8, n_d=2, true_g=0.5, reps=300, boot=1000,
                    level=0.95, seed=20261211):
    """Median half-width of the 95% two-way-bootstrap interval of G_MPC = (F_MPC - F_RL) / (F_LF - F_RL) near the classifier
    threshold 0.5. MPC is one deterministic controller per day, so its day-to-day variation is shared by all 16 policies and
    shrinks only with days. day_sd = SD over days of the paired daily contrast F_MPC,j - F_LF,j (NOT MEASURED; bracketed).
    Policies enter through F_RL (seed SD cv_seed x LF). Planning only; no MPC outcome is used."""
    rng = np.random.default_rng(seed); n = n_seeds * n_d; S = s_frac * lf_mean; a = (1 - level) / 2; hw = []
    for _ in range(reps):
        F_rl = lf_mean - S + rng.normal(0, cv_seed * lf_mean, n)
        m = -(1 - true_g) * S + rng.normal(0, day_sd, n_days)              # F_MPC,j - F_LF,j per day
        iu = rng.integers(0, n, (boot, n)); idd = rng.integers(0, n_days, (boot, n_days))
        fb = F_rl[iu].mean(1); mb = m[idd].mean(1); den = lf_mean - fb
        g = np.where(den > 0, (mb + lf_mean - fb) / np.where(den > 0, den, 1), 1e12)
        hw.append((np.quantile(g, 1 - a) - np.quantile(g, a)) / 2)
    return float(np.median(hw))


def mpc_days(cal):
    print("== mpc_days (deviation DP1/DP2 confirmation; planning only) ==")
    lf = cal["planning"]["LF_kappa1.2"]["mean_l_per_day"]; dsd = cal["planning"]["paired_day_sd_l_shield_contrast_proxy"]
    print("95%% half-width of G_MPC at G = 0.5, S/LF 0.10, cv_seed 0.05, 8 seeds x 2 d; day SD of F_MPC - F_LF bracketed "
          "(%.2f L = shield-contrast proxy, x2, x4; NOT MEASURED)" % dsd)
    print("day SD (L) | 50 days | 100 days | 300 days | ratio 50/100")
    for k in (1, 2, 4):
        h = [g_mpc_halfwidth(lf, 0.10, 0.05, k * dsd, nd) for nd in (50, 100, 300)]
        print("%5.1f | %.3f | %.3f | %.3f | %.2f" % (k * dsd, h[0], h[1], h[2], h[0] / h[1]))
    # As-built shield (P2 commit 04d84f7): shield_action applies commitment condition C by default (use_c=True). The G1
    # planning proxy (8.07 L) was measured before C existed. Re-measure the same proxy (SD only; mean never printed).
    from experiments.sim import MinigridParams, simulate, LoadFollowing, ShieldedController
    import experiments.sim.controllers as _ctl, experiments.sim.reserve as _res
    hb = cal["history_bounds"]; p = MinigridParams().but(kappa=1.2, d_steps=6, eps_frac=cal["anchors"]["eps_levels_kw"][1] / 100.0)
    adj = lambda r: r["fuel_l"] + FUEL_ADJ * (0.8 * p.batt_kwh - r["soc_end"])
    orig = _res.shield_action; sds = {}
    for use_c in (False, True):
        f = (lambda *a, **k: orig(*a, **{**k, "use_c": False})) if not use_c else orig
        _res.shield_action = f; _ctl.shield_action = f
        d = np.array([adj(simulate(p, ShieldedController(LoadFollowing()), s)) - adj(simulate(p, _FFShield(LoadFollowing(), hb), s))
                      for s in CAL_SEEDS])
        sds[use_c] = (float(d.std(ddof=1)), float(1.4826 * np.median(np.abs(d - np.median(d)))))
    _res.shield_action = orig; _ctl.shield_action = orig
    print("paired day SD proxy (LF+(R*) vs LF+ff, kappa 1.2, d 6, eps_low, calibration days): without C %.2f L (MAD-SD %.2f); "
          "with C (as built) %.2f L (MAD-SD %.2f)" % (sds[False] + sds[True]))
    sd_c = sds[True][0]; lv = 1 - 0.05 / 4
    print("Q3 at the C-based day SD %.2f L, 4 tests (98.75%%), S/LF 0.10, cv_seed 0.05, cv_c 0.01, 8 seeds:" % sd_c)
    print("shared share of day variance | days | halfwidth pp | P(support | dG=-0.10) | P(refute | dG=0)")
    for share in (1.0, 0.5, 0.25):
        for nd in (300, 600, 1000):
            r1 = q3_mc_crossed(lf, 0.10, 0.05, 0.01, 8, -0.10, sd_c * math.sqrt(share), n_days=nd, alpha_level=lv, reps=300)
            r0 = q3_mc_crossed(lf, 0.10, 0.05, 0.01, 8, 0.0, sd_c * math.sqrt(share), n_days=nd, alpha_level=lv, reps=300, seed=20261209)
            print("%.2f | %d | %5.1f | %.2f | %.3f" % (share, nd, r1["halfwidth_pp"], r1["p_support"], r0["p_refute"]))
    print("G_MPC 95%% half-width at the C-based day SD: 50 days %.3f, 100 days %.3f, 300 days %.3f" %
          tuple(g_mpc_halfwidth(lf, 0.10, 0.05, sd_c, nd) for nd in (50, 100, 300)))


# ---------------------------------------------------------------- DP3 sizing (2026-12-08): measured variance components
VC_PATH = os.path.join(ROOT, "results", "pilot", "q3_variance", "variance_components.json")


def q3_mc_components(vc_num, vc_den, S, true_dG, n_units, n_days, reps=200, boot=1000, alpha_level=1 - 0.05 / 4,
                     margin=0.10, seed=20261212):
    """Q3 estimator under a crossed policy x day model with MEASURED variance components (PILOT, dev days).
    Numerator c_ij = F_R*C - F_ff = true_dG*S + a_i + b_j + e_ij; denominator s_ij = F_LF - F_RL = S + a'_i + b'_j + e'_ij,
    components from the pilot (var_policy, var_day, var_resid); numerator and denominator drawn independently (their
    covariance was not measured). Two-way bootstrap as frozen: policy and day indices resampled independently, the same day
    indices for every policy and both quantities; non-positive denominator -> +inf (1e12). S (the saving) is ASSUMED, never
    taken from the pilot."""
    rng = np.random.default_rng(seed); a = (1 - alpha_level) / 2; sup = ref = 0; hw = []
    sd = lambda vc, k: math.sqrt(vc[k])
    for _ in range(reps):
        C = (true_dG * S + rng.normal(0, sd(vc_num, "var_policy"), (n_units, 1)) + rng.normal(0, sd(vc_num, "var_day"), (1, n_days))
             + rng.normal(0, sd(vc_num, "var_resid"), (n_units, n_days)))
        D = (S + rng.normal(0, sd(vc_den, "var_policy"), (n_units, 1)) + rng.normal(0, sd(vc_den, "var_day"), (1, n_days))
             + rng.normal(0, sd(vc_den, "var_resid"), (n_units, n_days)))
        wi = rng.multinomial(n_units, np.full(n_units, 1 / n_units), boot).astype(float)    # boot x n
        wj = rng.multinomial(n_days, np.full(n_days, 1 / n_days), boot).astype(float)       # boot x N
        cb = (wi * (C @ wj.T).T).sum(1) / (n_units * n_days)
        db = (wi * (D @ wj.T).T).sum(1) / (n_units * n_days)
        g = np.where(db > 0, cb / np.where(db > 0, db, 1), 1e12)
        lo, hi = np.quantile(g, a), np.quantile(g, 1 - a); est = C.mean() / D.mean()
        sup += hi < 0; ref += (lo > 0) & (est > margin); hw.append((hi - lo) / 2)
    return dict(halfwidth_pp=float(np.median(hw)) * 100, p_support=sup / reps, p_refute=ref / reps)


def dp3(cal):
    print("== dp3 sizing (PILOT variance components, development days 210-309; no effect size read or printed) ==")
    vc = json.load(open(VC_PATH)); lf = cal["planning"]["LF_kappa1.2"]["mean_l_per_day"]
    z = 2.4977054744276   # norm.ppf(1 - 0.0125/2), two-sided 98.75%
    z80 = 0.8416212335729143
    num = {13: vc["e13 R*C minus ff"], 92: vc["e92 R*C minus ff"]}; den = {13: vc["e13 RL minus LF"], 92: vc["e92 RL minus LF"]}
    # eps 0: not measured -> eps 13 components (closest; same shield regime, R* feasible on all calibration days).
    # eps 53: not measured -> component-wise maximum of eps 13 and eps 92 (conservative bracket).
    mx = lambda x, y: {k: max(x[k], y[k]) for k in ("var_policy", "var_day", "var_resid")}
    num[0], den[0] = num[13], den[13]; num[53], den[53] = mx(num[13], num[92]), mx(den[13], den[92])
    Ns = (300, 500, 700, 950)
    print("Normal-approximation SE of the litre contrast (16 units) and minimum detectable difference at power 0.80, 98.75%:")
    print("eps | SD policy | SD day | SD resid | SE at N=300 / 500 / 700 / 950 (L/day) | MDD at N=950 (L/day) | MDD / LF fuel")
    for e in (0, 13, 53, 92):
        v = num[e]; se = [math.sqrt(v["var_policy"] / 16 + v["var_day"] / n + v["var_resid"] / (16 * n)) for n in Ns]
        mdd = (z + z80) * se[-1]
        print("%2d | %5.1f | %5.1f | %5.1f | %s | %5.1f | %.2f" % (e, math.sqrt(v["var_policy"]), math.sqrt(v["var_day"]),
              math.sqrt(v["var_resid"]), " / ".join("%.1f" % x for x in se), mdd, mdd / lf))
    v = num[13]; vp_lo, vp_hi = v["var_policy"] * 4 / 11.143, v["var_policy"] * 4 / 0.4844   # chi2(4) 95% interval, 5 seeds
    print("eps 13 SD policy, 95%% interval from 5 seeds (chi-square, df 4): %.1f-%.1f L" % (math.sqrt(vp_lo), math.sqrt(vp_hi)))
    print("Policy units needed for power 0.80 at a contrast of d L/day (eps 13, day terms at N=950): ", end="")
    for d in (2.55, 12.7, 25.5, 63.7):
        need = v["var_policy"] / ((d / (z + z80)) ** 2 - v["var_day"] / 950) if (d / (z + z80)) ** 2 > v["var_day"] / 950 else float("inf")
        print("d=%.1f -> %s units (%s seeds)" % (d, ("%.0f" % need) if need != float("inf") else "inf",
                                                  ("%.0f" % math.ceil(need / 2)) if need != float("inf") else "inf"), end="; ")
    print()
    print("Monte Carlo, frozen two-way bootstrap, 98.75%%, P(support | dG = -0.10) and P(refute | dG = 0); S ASSUMED as S/LF:")
    print("eps | S/LF | seeds | N | halfwidth pp | P(support) | P(refute | 0)")
    for e in (0, 13, 53, 92):
        for s_frac in (0.10, 0.30):
            for seeds in (8, 16):
                for n in ((300, 950) if seeds == 8 else (300,)):
                    r1 = q3_mc_components(num[e], den[e], s_frac * lf, -0.10, 2 * seeds, n)
                    r0 = q3_mc_components(num[e], den[e], s_frac * lf, 0.0, 2 * seeds, n, seed=20261213)
                    print("%2d | %.2f | %d | %d | %6.1f | %.2f | %.3f" % (e, s_frac, seeds, n, r1["halfwidth_pp"], r1["p_support"], r0["p_refute"]))


# ---------------------------------------------------------------- pilot instrument check behind validation V15
def shieldcheck():
    """PILOT, DEV days 0-19: episode-level avoidable shortfall A = U(shielded) - U(fallback from the same start) for an inner
    policy that never starts the generator, under the current R* shield. Default inverter limit (120 kW) and a binding one
    (90 kW). Shows whether the shield covers inverter-limited (power) shortfall during the generator delay."""
    from experiments.sim import MinigridParams, simulate, FallbackController, ShieldedController

    class GenOff:
        name = "genoff"
        def reset(self, env): pass
        def act(self, env): return (0.0, 0.0, 1.0)
    print("== shieldcheck (PILOT, DEV days 0-19) ==")
    for p_inv in (120.0, 90.0):
        p = MinigridParams().but(p_inv_kw=p_inv, kappa=1.2, d_steps=6, eps_frac=0.13)
        for mode in ("ar1", "worst"):
            A = [simulate(p, ShieldedController(GenOff()), s, error_mode=mode)["unserved_kwh"] -
                 simulate(p, FallbackController(), s, error_mode=mode)["unserved_kwh"] for s in range(20)]
            A = np.array(A)
            print("p_inv %.0f kW, mode %s: episodes 20, A > 1e-6 kWh in %d, max A %.2f kWh" % (p_inv, mode, int((A > 1e-6).sum()), A.max()))


def main():
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    cal = None
    if what in ("calibrate", "all"):
        cal = calibrate()
    elif os.path.exists(OUT):
        cal = json.load(open(OUT))
    if what in ("budget", "all"):
        budget(cal)
    if what in ("shieldcheck", "all"):
        shieldcheck()
    if what in ("power", "all"):
        if cal is None:
            raise SystemExit("run calibrate first")
        power(cal)
    if what in ("dp3", "all"):
        if cal is None:
            raise SystemExit("run calibrate first")
        dp3(cal)
    if what in ("mpc_days", "all"):
        if cal is None:
            raise SystemExit("run calibrate first")
        mpc_days(cal)
    if what in ("sensitivity", "all"):
        if cal is None:
            raise SystemExit("run calibrate first")
        sensitivity(cal)
    return 0


if __name__ == "__main__":
    sys.exit(main())
