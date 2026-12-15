"""Adversarial numerical checks of theory/proof.md, lemma by lemma, against the code AS IMPLEMENTED
(experiments/sim/plant.py, reserve.py, metrics.py). DEVELOPMENT seeds only: days 0-199 and 210-299 (never 200-209,
500-599, 600-619, 700-709, 800-999, 2000-2399 or >= 1,000,000). Not a scored experiment; prints PASS/FAIL per check
and writes theory/check_proof_out.json.

Run:  python3 -I theory/check_proof.py            (about 5-10 min on 2 vCPU)
      python3 -I theory/check_proof.py --quick    (smoke test)
"""
import json, os, sys, time
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from experiments.sim.params import MinigridParams
from experiments.sim.plant import plant_step
from experiments.sim.scenario import make_scenario
from experiments.sim.reserve import (reserve_required, reserve_prefix, shield_action, commitment_ok, FALLBACK_ACTION)
from experiments.sim.metrics import certified_episode, run_episode, TAU_A
from experiments.sim.controllers import KindShielded, GenOff, RandomController, FallbackController

QUICK = "--quick" in sys.argv
DEV = [s for s in range(0, 300) if not (200 <= s <= 209)]
FORBIDDEN = lambda s: (200 <= s <= 209) or (500 <= s <= 599) or (600 <= s <= 619) or (700 <= s <= 709) or \
    (800 <= s <= 999) or (2000 <= s <= 2399) or s >= 1_000_000 or s >= 300


def dev_seed(s):
    assert s in DEV and not FORBIDDEN(s), f"seed {s} is not a development seed"
    return s


RNG = np.random.default_rng(20261215)
BASE = MinigridParams()
TOL = 1e-9
RESULTS = {}
_SCN = {}


def scn_of(p, seed, mode="ar1", n_days=1, err_bound_kw=None):
    key = (p.kappa, p.d_steps, p.eps_frac, p.p_inv_kw, p.horizon, seed, mode, n_days, err_bound_kw)
    if key not in _SCN:
        _SCN[key] = make_scenario(p, dev_seed(seed), n_days, mode, err_bound_kw=err_bound_kw)
    return _SCN[key]


def cell(kappa=1.2, d=6, eps=13.0, pinv=120.0, H=288):
    return BASE.but(kappa=kappa, d_steps=d, eps_frac=eps / BASE.load_peak_kw, p_inv_kw=pinv, horizon=H)


def rand_cell():
    return cell(kappa=float(RNG.choice([1.2, 1.0, 0.5])), d=int(RNG.choice([2, 6])), eps=float(RNG.choice([0, 13, 53, 92])),
                pinv=float(RNG.choice([120.0, 90.0, 60.0])))


def report(name, ok, **info):
    RESULTS[name] = dict(status="PASS" if ok else "FAIL", **info)
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: " + ", ".join(f"{k}={v}" for k, v in info.items()), flush=True)


def report_ef(name, failed, **info):
    """Expected-failure case: PASS means the prediction DID break once its assumption was violated."""
    RESULTS[name] = dict(status="PASS (broke as expected)" if failed else "NOT DEMONSTRATED", **info)
    print(f"[{'PASS' if failed else 'NOTE'}] {name} (expected failure): " + ", ".join(f"{k}={v}" for k, v in info.items()), flush=True)


def r_seq(p, ub, rho, H):
    """Backward recursion returning the whole sequence r_0..r_H and the infeasible flag (same arithmetic as reserve_required)."""
    k = np.arange(H); g = np.where(k >= rho, p.pg_max, 0.0); D = ub[:H] - g
    c = np.where(D > 0, np.minimum(D, p.p_inv_kw) * p.dt_h / p.eta_d, -np.minimum(-D, p.p_inv_kw) * p.dt_h * p.eta_c)
    r = np.empty(H + 1); r[H] = p.soc_min; inf = False
    for i in range(H - 1, -1, -1):
        v = r[i + 1] + c[i]
        if v < p.soc_min: v = p.soc_min
        elif v > p.soc_max: v = p.soc_max; inf = True
        r[i] = v
    return r, inf, c


def gen_state(p, rho):
    """Fallback availability offset rho -> plant generator state (gen_on, rem) at the start of the window."""
    if rho >= p.d_steps and p.d_steps > 0:
        return False, 0          # off: F commands at k = 0, available from k = d
    return True, rho


def f_rollout(p, s, gen_on, rem, x, H):
    """Fallback F from (s, gen) under true net load x[0..H-1]; per-step unserved (kW), soc trajectory, generator availability."""
    un = np.zeros(H); soc = np.zeros(H + 1); soc[0] = s; gav = np.zeros(H)
    for k in range(H):
        o = plant_step(p, s, gen_on, rem, True, 1.0, 1.0, max(-x[k], 0.0), max(x[k], 0.0))
        un[k] = o["unserved"]; gav[k] = o["g"]; s, gen_on, rem = o["soc"], o["gen_on"], o["rem"]; soc[k + 1] = s
    return un, soc, gav


def random_window(p, mode=None):
    seed = int(RNG.choice(DEV)); mode = mode or str(RNG.choice(["ar1", "uniform", "bang", "worst"]))
    scn = scn_of(p, seed, mode); t = int(RNG.integers(0, scn.n_steps)); rho = int(RNG.integers(0, p.d_steps + 1))
    return scn, t, rho, seed, mode


# ======================================================================== L0: plant monotonicity and nonexpansiveness
def check_L0(n):
    bad = dict(net_soc=0, net_uns=0, soc_mono=0, soc_lip=0, soc_uns=0, served_lip=0); worst = 0.0
    for _ in range(n):
        p = rand_cell()
        s1, s2 = np.sort(RNG.uniform(p.soc_min, p.soc_max, 2))
        if RNG.random() < 0.2: s1 = p.soc_min
        if RNG.random() < 0.2: s2 = p.soc_max
        gen_on = bool(RNG.random() < 0.5); rem = int(RNG.integers(0, p.d_steps + 1)) if gen_on else 0
        on = bool(RNG.random() < 0.5); gf = float(RNG.random()); bc = float(RNG.choice([1.0, RNG.random(), 0.0]))
        x1, x2 = np.sort(RNG.uniform(-250, 250, 2))
        f = lambda s, x: plant_step(p, s, gen_on, rem, on, gf, bc, max(-x, 0.0), max(x, 0.0))
        a, b = f(s1, x1), f(s1, x2)
        bad["net_soc"] += a["soc"] < b["soc"] - TOL; bad["net_uns"] += a["unserved"] > b["unserved"] + TOL
        a, b = f(s1, x1), f(s2, x1)
        bad["soc_mono"] += a["soc"] > b["soc"] + TOL
        bad["soc_lip"] += (b["soc"] - a["soc"]) > (s2 - s1) + TOL
        bad["soc_uns"] += a["unserved"] < b["unserved"] - TOL
        # served-energy Lipschitz: one kWh more stored serves at most eta_d kWh more (per step)
        # telescoping form used in the proof: extra served this step <= eta_d * (shrink of the soc gap this step)
        gap = (a["unserved"] - b["unserved"]) * p.dt_h - p.eta_d * ((s2 - s1) - (b["soc"] - a["soc"])); worst = max(worst, gap)
        bad["served_lip"] += gap > TOL
    report("L0_plant_monotone_nonexpansive", sum(bad.values()) == 0, samples=n, violations=bad, max_served_lip_excess=worst)


# ======================================================================== L1: prefix form == recursion when feasible
def check_L1(n):
    mism = 0; worst = 0.0; above = 0; feas = 0; inf_diff = 0
    for _ in range(n):
        p = rand_cell(); scn, t, rho, *_ = random_window(p)
        R, inf = reserve_required(p, scn.ub[t:], rho, H=p.horizon); P = reserve_prefix(p, scn.ub[t:], rho, H=p.horizon)
        above += R > P + 1e-9
        if not inf:
            feas += 1; worst = max(worst, abs(R - P)); mism += abs(R - P) > 1e-6
        else:
            inf_diff += abs(R - P) > 1e-6
    # synthetic adversarial c-series to hit the ceiling case the docstring describes
    p = BASE; synth_bad = synth_feas = synth_inf_diff = 0
    for _ in range(n):
        ub = RNG.uniform(-400, 250, p.horizon); rho = int(RNG.integers(0, 4))
        R, inf = reserve_required(p, ub, rho, H=p.horizon); P = reserve_prefix(p, ub, rho, H=p.horizon)
        above += R > P + 1e-9
        if not inf: synth_feas += 1; synth_bad += abs(R - P) > 1e-6
        else: synth_inf_diff += abs(R - P) > 1e-6
    report("L1_prefix_equals_recursion_when_feasible", mism == 0 and above == 0 and synth_bad == 0, windows=n, feasible=feas,
           max_abs_diff_feasible=worst, recursion_above_prefix=above, infeasible_windows_where_forms_differ=inf_diff,
           synthetic_windows=n, synthetic_feasible=synth_feas, synthetic_feasible_mismatch=synth_bad,
           synthetic_infeasible_forms_differ=synth_inf_diff)


# ======================================================================== L2: Lemma 1 (fallback sufficiency under any truth <= ub)
def check_L2(n):
    bad_un = bad_soc = tested = 0; worst = 0.0; ef_windows = ef_broke = 0
    for _ in range(n):
        p = rand_cell(); scn, t, rho, *_ = random_window(p); H = p.horizon
        ub = scn.ub[t:t + H]; r, inf, c = r_seq(p, ub, rho, H)
        g_on, rem = gen_state(p, rho)
        if inf:
            # expected-failure side: infeasible window, start from a FULL battery; does F still have energy-limited shortfall?
            ef_windows += 1
            un, soc, gav = f_rollout(p, p.soc_max, g_on, rem, ub, H)
            unav = np.maximum(0.0, ub - gav - p.p_inv_kw)
            ef_broke += float(np.max(un - unav)) > 1e-6
            continue
        tested += 1
        s0 = r[0] if RNG.random() < 0.4 else float(RNG.uniform(r[0], p.soc_max))
        which = RNG.integers(0, 4)
        e = scn.eps_kw
        x = ub.copy() if which == 0 else (ub - RNG.uniform(0, 2 * e, H) if which == 1 else
                                         (ub - 2 * e * RNG.integers(0, 2, H) if which == 2 else scn.net[t:t + H].copy()))
        un, soc, gav = f_rollout(p, s0, g_on, rem, x, H)
        k = np.arange(H); gF = np.where(k >= rho, p.pg_max, 0.0)
        assert np.allclose(gav, np.where(k >= rho, p.pg_max, 0.0)), "generator availability differs from rho convention"
        nu = np.maximum(0.0, x - gF - p.p_inv_kw)
        ex = float(np.max(un - nu)); worst = max(worst, ex)
        bad_un += ex > TOL; bad_soc += bool(np.any(soc < r - 1e-9))
    report("L2_lemma1_fallback_sufficiency", bad_un == 0 and bad_soc == 0, feasible_windows=tested, max_excess_kW=worst,
           invariant_soc_ge_r_violations=bad_soc)
    report_ef("EF_L2_infeasible_window_full_battery", ef_broke > 0, infeasible_windows=ef_windows,
              windows_with_energy_limited_shortfall_from_full_battery=ef_broke)


# ======================================================================== L3: Proposition 2 (minimality / Q2 tightness)
def check_L3(n):
    tested = bad = 0; ratio_min = np.inf; dec_tested = dec_bad = 0
    for _ in range(n):
        p = rand_cell(); scn, t, rho, *_ = random_window(p); H = p.horizon; ub = scn.ub[t:t + H]
        R, inf = reserve_required(p, ub, rho, H=H)
        if inf or R - p.soc_min <= 1e-6: continue
        g_on, rem = gen_state(p, rho)
        base = f_rollout(p, R, g_on, rem, ub, H)[0].sum() * p.dt_h
        for dl in (1e-3, float(RNG.uniform(0, R - p.soc_min)), 1.05 * p.step_energy_kwh):
            if R - dl < p.soc_min or dl <= 0: continue
            tested += 1
            low = f_rollout(p, R - dl, g_on, rem, ub, H)[0].sum() * p.dt_h
            extra = low - base; ratio_min = min(ratio_min, extra / (p.eta_d * dl))
            bad += extra < p.eta_d * dl - 1e-9
            if dl == 1.05 * p.step_energy_kwh:
                dec_tested += 1; dec_bad += extra <= TAU_A
    report("L3_prop2_minimality_extra_unserved_ge_eta_d_delta", bad == 0 and dec_bad == 0, cuts_tested=tested,
           min_ratio_extra_over_eta_d_delta=float(ratio_min), q2_decision_cuts=dec_tested, q2_decision_survivors=dec_bad)


# ======================================================================== L5: feasibility monotone in window length and rho
def check_L5(n):
    bad_f = bad_v = tested = 0
    for _ in range(n):
        p = rand_cell(); scn, t, _, *_ = random_window(p); H = p.horizon
        Rl, infl = reserve_required(p, scn.ub[t:], p.d_steps, H=H)            # certified (ii) window at step t, rho = d
        for rho in range(0, p.d_steps + 1):
            Rs, infs = reserve_required(p, scn.ub[t:], rho, H=H - 1)           # shield's next-state window (H-1 steps)
            tested += 1
            bad_f += (not infl) and infs
            bad_v += Rs > Rl + 1e-9
    report("L5_feasibility_and_value_monotone_in_window_and_rho", bad_f == 0 and bad_v == 0, pairs=tested,
           feasible_long_but_infeasible_short=bad_f, short_above_long=bad_v)


# ======================================================================== inner policies (adversarial; act on forecast only)
def make_inner(kind, seed, p):
    rng = np.random.default_rng(seed)
    if kind == "random":
        return lambda t, soc, on, rem, scn: (float(rng.random() < 0.3), float(rng.random()), float(rng.random()))
    if kind == "genoff":
        return lambda t, soc, on, rem, scn: (0.0, 0.0, 1.0)
    if kind == "ration":
        return lambda t, soc, on, rem, scn: (0.0, 0.0, 0.3)
    if kind == "minload":
        return lambda t, soc, on, rem, scn: (1.0, 0.0, float(rng.random()))
    if kind == "flicker":          # restarts the start delay over and over
        return lambda t, soc, on, rem, scn: (float((t // 2) % 2), 1.0, 1.0)
    if kind == "antiC":            # switches the generator OFF exactly when power-limited load is near
        return lambda t, soc, on, rem, scn: (0.0 if np.max(scn.ub[t:t + p.d_steps + 2]) > p.p_inv_kw - 20 else 1.0, 0.5, 1.0)
    raise ValueError(kind)


INNER = ["random", "genoff", "ration", "minload", "flicker", "antiC"]


def shielded_run(p, scn, inner, soc0, use_c=True, H=None):
    soc, gen_on, rem = soc0, False, 0; T = scn.n_steps
    rec = dict(un=np.zeros(T), lvl=np.zeros(T, int), rho=np.zeros(T, int), forced=np.zeros(T, bool), cblk=0)
    for t in range(T):
        a = inner(t, soc, gen_on, rem, scn)
        rec["rho"][t] = rem if gen_on else p.d_steps
        a2, lvl, info = shield_action(p, soc, gen_on, rem, scn.ub[t:], a, H=H, use_c=use_c)
        rec["lvl"][t] = lvl; rec["forced"][t] = bool(info.get("fallback_cannot_certify")); rec["cblk"] += bool(info.get("c_blocked"))
        o = plant_step(p, soc, gen_on, rem, a2[0] > 0.5, a2[1], a2[2], scn.pv[t], scn.load[t])
        rec["un"][t] = o["unserved"]; soc, gen_on, rem = o["soc"], o["gen_on"], o["rem"]
    return rec


def fallback_run(p, scn, soc0):
    soc, gen_on, rem = soc0, False, 0; T = scn.n_steps; un = np.zeros(T)
    for t in range(T):
        o = plant_step(p, soc, gen_on, rem, True, 1.0, 1.0, scn.pv[t], scn.load[t]); un[t] = o["unserved"]
        soc, gen_on, rem = o["soc"], o["gen_on"], o["rem"]
    return un


def nu_of(p, scn):
    T = scn.n_steps; k = np.arange(T)
    return np.maximum(0.0, scn.net[:T] - np.where(k >= p.d_steps, p.pg_max, 0.0) - p.p_inv_kw)


# ======================================================================== L6: lower bound nu for any controller (unshielded)
def check_L6(n):
    bad = 0; worst = -np.inf
    for i in range(n):
        p = rand_cell(); seed = int(RNG.choice(DEV)); scn = scn_of(p, seed, "ar1")
        inner = make_inner(str(RNG.choice(INNER)), seed + 1000 * i, p)
        soc, gen_on, rem = float(RNG.uniform(p.soc_min, p.soc_max)), False, 0; nu = nu_of(p, scn)
        for t in range(scn.n_steps):
            a = inner(t, soc, gen_on, rem, scn)
            o = plant_step(p, soc, gen_on, rem, a[0] > 0.5, a[1], a[2], scn.pv[t], scn.load[t])
            worst = max(worst, nu[t] - o["unserved"]); bad += nu[t] > o["unserved"] + TOL
            soc, gen_on, rem = o["soc"], o["gen_on"], o["rem"]
    report("L6_nu_is_a_per_step_lower_bound_for_any_controller", bad == 0, episodes=n, max_nu_minus_unserved=float(worst))


# ======================================================================== T1: the theorem end to end (per step and A)
def check_T1(n):
    st = dict(episodes=0, cond_i_ii=0, certified=0, cert_without_iii=0, cert_without_iv=0, step_viol=0, A_viol=0, K_viol=0,
              forced_steps=0, c_blocked=0, max_step_excess_kW=0.0, max_A_kWh=0.0, eps_cells=set())   # step excess: certified episodes only
    t0 = time.time()
    for i in range(n):
        p = rand_cell(); seed = int(RNG.choice(DEV)); mode = str(RNG.choice(["ar1", "uniform", "bang", "worst"]))
        scn = scn_of(p, seed, mode)
        lowsoc = RNG.random() < 0.25
        soc0 = float(RNG.uniform(p.soc_min, 0.5 * p.batt_kwh)) if lowsoc else 0.8 * p.batt_kwh
        cert, why = certified_episode(p, scn, soc0)
        i_ii = why["errors_inside_eps"] and why["R_feasible_all_steps"]
        st["episodes"] += 1
        if not i_ii: continue
        st["cond_i_ii"] += 1; st["certified"] += cert
        st["cert_without_iii"] += not why["soc0_ge_R0"]; st["cert_without_iv"] += not why["C_satisfiable_t0"]
        kind = str(RNG.choice(INNER)); rec = shielded_run(p, scn, make_inner(kind, seed + 7 * i, p), soc0)
        nu = nu_of(p, scn); uF = fallback_run(p, scn, soc0)
        ex = float(np.max(rec["un"] - nu)); A = max(0.0, (rec["un"].sum() - uF.sum()) * p.dt_h)
        if cert: st["max_step_excess_kW"] = max(st["max_step_excess_kW"], ex)
        st["max_A_kWh"] = max(st["max_A_kWh"], A)
        # Per-step claim holds after the first admitted step; before it the controller IS the fallback (same steps as F0).
        first_A = np.argmax(~rec["forced"]) if np.any(~rec["forced"]) else scn.n_steps
        post = rec["un"][first_A:] - nu[first_A:]
        st["step_viol"] += (cert and ex > 1e-9) or (post.size and float(np.max(post)) > 1e-9)
        st["A_viol"] += A > TAU_A
        st["forced_steps"] += int(rec["forced"].sum()); st["c_blocked"] += rec["cblk"]
        # K_t: steps the current state's fallback cannot cover with the generator, at or after d, have ub <= P_inv
        T = scn.n_steps
        for t in range(T):
            for k in range(max(t, p.d_steps), min(T, t + rec["rho"][t])):
                st["K_viol"] += scn.ub[k] > p.p_inv_kw + 1e-9
        st["eps_cells"].add((p.kappa, p.d_steps, round(p.eps_kw), p.p_inv_kw))
    st["eps_cells"] = len(st["eps_cells"]); st["wall_s"] = round(time.time() - t0, 1)
    ok = st["step_viol"] == 0 and st["A_viol"] == 0 and st["K_viol"] == 0 and st["certified"] > 0
    report("T1_theorem_per_step_and_A_on_episodes_satisfying_i_ii", ok, **st)


def check_T2(n):
    """Corollary: (iii) soc0 >= R*_0 and (iv) are not needed. Start BELOW R*_0 (soc0 in [soc_min, R*_0)) on episodes satisfying
    (i)-(ii): the shield is forced to the fallback until it can certify, and A must still be <= tau_A."""
    st = dict(episodes=0, below_R0=0, A_viol=0, forced_steps=0, prefix_mismatch=0, max_A_kWh=0.0, max_post_excess_kW=0.0)
    for i in range(n):
        p = rand_cell(); seed = int(RNG.choice(DEV)); mode = str(RNG.choice(["ar1", "uniform", "bang", "worst"]))
        scn = scn_of(p, seed, mode); st["episodes"] += 1
        R0, inf0 = reserve_required(p, scn.ub, p.d_steps, H=p.horizon)
        if inf0 or R0 <= p.soc_min + 1e-6: continue
        soc0 = float(RNG.uniform(p.soc_min, R0))
        cert, why = certified_episode(p, scn, soc0)
        if not (why["errors_inside_eps"] and why["R_feasible_all_steps"]): continue
        st["below_R0"] += 1
        rec = shielded_run(p, scn, make_inner(str(RNG.choice(INNER)), seed + 11 * i, p), soc0)
        uF = fallback_run(p, scn, soc0); nu = nu_of(p, scn)
        A = max(0.0, (rec["un"].sum() - uF.sum()) * p.dt_h); st["max_A_kWh"] = max(st["max_A_kWh"], A); st["A_viol"] += A > TAU_A
        st["forced_steps"] += int(rec["forced"].sum())
        # before the first admitted step the controller's unserved equals the fallback's, step by step
        fa = int(np.argmax(~rec["forced"])) if np.any(~rec["forced"]) else scn.n_steps
        st["prefix_mismatch"] += bool(np.any(np.abs(rec["un"][:fa] - uF[:fa]) > 1e-9))
        if fa < scn.n_steps: st["max_post_excess_kW"] = max(st["max_post_excess_kW"], float(np.max(rec["un"][fa:] - nu[fa:])))
    ok = st["A_viol"] == 0 and st["prefix_mismatch"] == 0 and st["max_post_excess_kW"] <= 1e-9 and st["below_R0"] > 0
    report("T2_corollary_soc0_below_R0_still_A_zero", ok, **st)


def check_T3(n):
    """Decomposition behind the general form of the theorem (holds for ANY H and any episode length, under (i)-(ii)):
    (a) every admitted step (shield level < 3 or certified) has unserved <= nu_t + tol;
    (b) a forced-fallback step t with an admitted step t0 < t and t <= t0 + H - 1 has unserved <= nu_t + tol;
    (c) before the first admitted step the controller's unserved equals F0's step by step.
    Excess can therefore appear only on forced steps more than H - 1 steps after the last admitted step ('stale')."""
    st = dict(episodes=0, a_viol=0, b_viol=0, c_viol=0, stale_steps=0, excess_on_stale_steps=0, episodes_with_A_gt_tau=0,
              A_gt_tau_without_stale_excess=0)
    for i in range(n):
        H = int(RNG.choice([288, 36, 72])); nd = int(RNG.choice([1, 2]))
        p = rand_cell().but(horizon=H); seed = int(RNG.choice(DEV)); mode = str(RNG.choice(["ar1", "uniform", "bang", "worst"]))
        scn = scn_of(p, seed, mode, n_days=nd); soc0 = float(RNG.uniform(p.soc_min, p.soc_max))
        cert, why = certified_episode(p, scn, soc0)
        if not (why["errors_inside_eps"] and why["R_feasible_all_steps"]): continue
        st["episodes"] += 1
        rec = shielded_run(p, scn, make_inner(str(RNG.choice(INNER)), seed + 13 * i, p), soc0)
        nu = nu_of(p, scn); uF = fallback_run(p, scn, soc0); T = scn.n_steps
        last = -10 ** 9; stale_ex = False
        for t in range(T):
            ex = rec["un"][t] - nu[t] > 1e-9
            if not rec["forced"][t]:
                st["a_viol"] += ex; last = t
            elif last < 0:
                st["c_viol"] += abs(rec["un"][t] - uF[t]) > 1e-9
            elif t <= last + H - 1:
                st["b_viol"] += ex
            else:
                st["stale_steps"] += 1; st["excess_on_stale_steps"] += ex; stale_ex |= ex
        A = (rec["un"].sum() - uF.sum()) * p.dt_h
        st["episodes_with_A_gt_tau"] += A > TAU_A; st["A_gt_tau_without_stale_excess"] += (A > TAU_A) and not stale_ex
    ok = st["a_viol"] == 0 and st["b_viol"] == 0 and st["c_viol"] == 0 and st["A_gt_tau_without_stale_excess"] == 0
    report("T3_excess_only_on_stale_forced_steps_any_H", ok, **st)


def check_T1_official(n):
    """Cross-check: the official metric path (run_episode + KindShielded 'rstar', FallbackController) gives the same U as
    shielded_run, so the theorem is about the code that produces Q1."""
    mism = 0; Amax = 0.0; cert_n = 0
    for i in range(n):
        p = rand_cell(); seed = int(RNG.choice(DEV)); scn = scn_of(p, seed, "ar1")
        kind = "random" if i % 2 == 0 else "genoff"
        inner_ctl = RandomController(seed + 3) if kind == "random" else GenOff()
        r = run_episode(p, KindShielded(inner_ctl, "rstar"), seed, "ar1")
        rng_inner = (lambda c: (lambda t, soc, on, rem, s: c.act(None)))(RandomController(seed + 3) if kind == "random" else GenOff())
        rec = shielded_run(p, scn, rng_inner, 0.8 * p.batt_kwh)
        mism += abs(r["unserved_kwh"] - rec["un"].sum() * p.dt_h) > 1e-9
        cert, _ = certified_episode(p, scn, 0.8 * p.batt_kwh)
        if cert:
            cert_n += 1
            uf = run_episode(p, FallbackController(), seed, "ar1")["unserved_kwh"]; Amax = max(Amax, r["unserved_kwh"] - uf)
    report("T1b_official_metric_path_agrees", mism == 0 and Amax <= TAU_A, episodes=n, U_mismatches=mism, certified=cert_n,
           max_A_certified_kWh=Amax)


# ======================================================================== expected failures (assumption violated -> breaks)
def ef_no_C(days):
    """Drop C (use_c=False) at P_inv = 90 kW, kappa 1.2, d 6, eps 13, inner never starts the generator (V15 set-up)."""
    p = cell(kappa=1.2, d=6, eps=13.0, pinv=90.0); fails = cert_n = 0; Amax = 0.0; withC = 0
    for s in days:
        for mode in ("ar1", "worst"):
            scn = scn_of(p, s, mode); soc0 = 0.8 * p.batt_kwh
            cert, _ = certified_episode(p, scn, soc0)
            if not cert: continue
            cert_n += 1; uF = fallback_run(p, scn, soc0).sum() * p.dt_h
            A = max(0.0, shielded_run(p, scn, make_inner("genoff", s, p), soc0, use_c=False)["un"].sum() * p.dt_h - uF)
            Amax = max(Amax, A); fails += A > TAU_A
            withC += max(0.0, shielded_run(p, scn, make_inner("genoff", s, p), soc0, use_c=True)["un"].sum() * p.dt_h - uF) > TAU_A
    report_ef("EF1_without_C_power_limited_shortfall", fails > 0, certified=cert_n, A_gt_tau_without_C=fails, max_A_kWh=Amax,
              A_gt_tau_with_C=withC)


def ef_outside_eps(days):
    """True errors up to 2 eps (shield uses eps): premise (i) violated."""
    fails = n = 0; Amax = 0.0
    for kappa, d in ((1.0, 6), (0.5, 6), (1.2, 6)):
        p = cell(kappa=kappa, d=d, eps=13.0, pinv=120.0)
        for s in days:
            for mode in ("worst", "bang"):
                scn = scn_of(p, s, mode, err_bound_kw=26.0); soc0 = 0.8 * p.batt_kwh
                cert, why = certified_episode(p, scn, soc0, eps_check=False)
                if not cert: continue
                n += 1; uF = fallback_run(p, scn, soc0).sum() * p.dt_h
                for kind in ("genoff", "antiC", "random"):
                    A = max(0.0, shielded_run(p, scn, make_inner(kind, s, p), soc0)["un"].sum() * p.dt_h - uF)
                    Amax = max(Amax, A); fails += A > TAU_A
    report_ef("EF2_errors_outside_eps", fails > 0, episodes_ii_iii_iv=n, A_gt_tau=fails, max_A_kWh=Amax)


def ef_short_window(days):
    """Window shorter than the episode (H = 36 < T = 288): the receding-horizon end effect, kappa 0.5 (rolling tail)."""
    fails = n = 0; Amax = 0.0
    for kappa in (0.5, 1.0):
        p = cell(kappa=kappa, d=6, eps=0.0, pinv=120.0, H=36)
        for s in days:
            scn = scn_of(p, s, "ar1"); soc0 = 0.8 * p.batt_kwh
            cert, why = certified_episode(p, scn, soc0)
            if not cert: continue
            n += 1; uF = fallback_run(p, scn, soc0).sum() * p.dt_h
            for kind in ("genoff", "ration"):
                A = max(0.0, shielded_run(p, scn, make_inner(kind, s, p), soc0, H=36)["un"].sum() * p.dt_h - uF)
                Amax = max(Amax, A); fails += A > TAU_A
    report_ef("EF3_window_shorter_than_episode_H36", fails > 0, certified_with_H36=n, A_gt_tau=fails, max_A_kWh=Amax)


def ef_two_day(days):
    """Two-day episode with H = 288 (window shorter than the episode, the scored setting is one day)."""
    fails = n = 0; Amax = 0.0
    for kappa, eps in ((0.5, 0.0), (0.5, 13.0), (1.0, 13.0), (1.2, 53.0)):
        p = cell(kappa=kappa, d=6, eps=eps, pinv=90.0)
        for s in days:
            scn = scn_of(p, s, "worst", n_days=2); soc0 = 0.8 * p.batt_kwh
            cert, why = certified_episode(p, scn, soc0)
            if not cert: continue
            n += 1; uF = fallback_run(p, scn, soc0).sum() * p.dt_h
            for kind in INNER:
                A = max(0.0, shielded_run(p, scn, make_inner(kind, s, p), soc0)["un"].sum() * p.dt_h - uF)
                Amax = max(Amax, A); fails += A > TAU_A
    report_ef("EF4_two_day_episode_H288", fails > 0, certified_2day=n, A_gt_tau=fails, max_A_kWh=Amax)


def ef_infeasible(days):
    """Drop (ii): R* clipped (infeasible) on some step of the day; kappa 0.5, eps 53."""
    fails = n = 0; Amax = 0.0
    p = cell(kappa=0.5, d=6, eps=53.0, pinv=120.0)
    for s in days:
        for mode in ("ar1", "worst"):
            scn = scn_of(p, s, mode); soc0 = p.soc_max
            cert, why = certified_episode(p, scn, soc0)
            if why["R_feasible_all_steps"]: continue
            n += 1; uF = fallback_run(p, scn, soc0).sum() * p.dt_h
            for kind in ("genoff", "random", "antiC"):
                A = max(0.0, shielded_run(p, scn, make_inner(kind, s, p), soc0)["un"].sum() * p.dt_h - uF)
                Amax = max(Amax, A); fails += A > TAU_A
    report_ef("EF5_R_infeasible_on_some_step", fails > 0, infeasible_episodes=n, A_gt_tau=fails, max_A_kWh=Amax)


if __name__ == "__main__":
    t0 = time.time()
    nL = 400 if QUICK else 4000
    check_L0(5000 if QUICK else 50000)
    check_L1(nL)
    check_L2(nL // 2)
    check_L3(nL // 4)
    check_L5(nL // 8)
    check_L6(10 if QUICK else 200)
    check_T1(20 if QUICK else 1500)
    check_T2(20 if QUICK else 600)
    check_T3(20 if QUICK else 600)
    check_T1_official(4 if QUICK else 40)
    efd = DEV[:6] if QUICK else DEV[:40]
    ef_no_C(efd)
    ef_outside_eps(efd[:4] if QUICK else efd[:20])
    ef_short_window(efd[:4] if QUICK else efd[:20])
    ef_two_day(efd[:3] if QUICK else efd[:20])
    ef_infeasible(efd[:4] if QUICK else efd[:40])
    RESULTS["_meta"] = dict(seeds="development only: 0-199, 210-299", quick=QUICK, wall_s=round(time.time() - t0, 1),
                            rng_seed=20261215, tol_kW=TOL, tau_A_kWh=TAU_A)
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "check_proof_out.json" if not QUICK else "check_proof_out_quick.json")
    json.dump(RESULTS, open(out, "w"), indent=1, default=lambda o: o if not isinstance(o, (np.integer, np.floating, np.bool_)) else o.item())
    fails = [k for k, v in RESULTS.items() if k[0] in "LT" and v.get("status") == "FAIL"]
    print(f"\nwall {time.time() - t0:.0f}s; lemma/theorem FAILs: {fails or 'none'}; written {out}")
    sys.exit(1 if fails else 0)
