"""PROTOCOL section 6 checks V1-V26. Each returns a dict(id, name, measured, tolerance, status, detail). DEVELOPMENT seeds only
(0-99; V20/V24 use DEV days; never 500-599, 800-999, 700-709 or >= 1,000,000). Run: python3 experiments/validate.py [--only V15,...]."""
import os, sys, time, json, itertools
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import numpy as np
from experiments.sim.env import ff_n_last
from experiments.sim import (MinigridParams, make_scenario, plant_step, reserve_required, reserve_prefix, shield_action, FALLBACK_ACTION,
                             MinigridEnv, LoadFollowing, FallbackController, RandomController, ShieldedController, GenOff, KindShielded,
                             simulate, HELDOUT_SEED_MIN)
from experiments.sim.scenario import Scenario
from experiments.sim.reserve import (commitment_ok, ff_bound, ff_shield_action_literal, reserve_by_rollout, rollout_excess)
from experiments.sim.metrics import (run_episode, avoidable_shortfall, certified_episode, q2_day, TAU_A, FUEL_ADJ, adjusted_fuel)
from experiments import design

KD = [(k, d) for k in design.KAPPA_LEVELS for d in design.D_LEVELS]


def res(id_, name, measured, tol, ok, detail=""):
    return dict(id=id_, name=name, measured=measured, tolerance=tol, status="PASS" if ok else "FAIL", detail=detail)


def rand_params(rng, kappa=None, d=None):
    p = MinigridParams(kappa=float(rng.choice([0.5, 1.0, 1.2, 1.6])) if kappa is None else kappa,
                       d_steps=int(rng.choice([0, 1, 2, 3, 6])) if d is None else d, eps_frac=float(rng.choice([0.0, 0.13, 0.53, 0.92])),
                       eta_c=float(rng.uniform(0.85, 1)), eta_d=float(rng.uniform(0.85, 1)), p_inv_kw=float(rng.uniform(60, 160)),
                       batt_kwh=float(rng.uniform(150, 600)), horizon=int(rng.choice([36, 144, 288])))
    return p


def run_fallback(p, soc, gen_on, rem, net_true, H):
    ex = 0.0
    for k in range(H):
        o = plant_step(p, soc, gen_on, rem, True, 1.0, 1.0, max(-net_true[k], 0.0), max(net_true[k], 0.0))
        g_avail = p.pg_max if o["rem_before"] == 0 else 0.0
        ex += max(0.0, o["unserved"] - max(0.0, net_true[k] - g_avail - p.p_inv_kw)) * p.dt_h
        soc, gen_on, rem = o["soc"], o["gen_on"], o["rem"]
    return ex


# ------------------------------------------------------------------ V1-V10 (carried over)
def v1():
    worst = 0.0; ledger_err = 0.0; viol = 0
    for seed in range(6):
        rng = np.random.default_rng(seed); p = rand_params(rng); s = make_scenario(p, seed)
        soc = float(rng.uniform(p.soc_min, p.soc_max)); g_on = False; rem = 0; soc0 = soc; led = 0.0
        for t in range(288):
            a = (float(rng.random() < 0.4), float(rng.random()), float(rng.random()))
            o = plant_step(p, soc, g_on, rem, a[0] > .5, a[1], a[2], s.pv[t], s.load[t])
            worst = max(worst, abs(s.pv[t] + o["g"] + o["p_dis"] - (s.load[t] - o["unserved"] + o["p_chg"] + o["dump"])))
            led += (o["p_chg"] * p.eta_c - o["p_dis"] / p.eta_d) * p.dt_h
            viol += not (p.soc_min - 1e-9 <= o["soc"] <= p.soc_max + 1e-9 and o["p_dis"] <= p.p_inv_kw + 1e-9 and o["p_chg"] <= p.p_inv_kw + 1e-9)
            soc, g_on, rem = o["soc"], o["gen_on"], o["rem"]
        ledger_err = max(ledger_err, abs((soc - soc0) - led))
    return res("V1", "energy balance and battery ledger", dict(max_step_resid_kw=worst, max_ledger_err_kwh=ledger_err, bound_violations=viol),
               "1e-9 kW per step; 1e-7 kWh per day", worst < 1e-9 and ledger_err < 1e-7 and viol == 0)


def v2():
    p = MinigridParams(d_steps=3, kappa=1.0); soc, g_on, rem = 300.0, False, 0; outs = []
    for t in range(6):
        o = plant_step(p, soc, g_on, rem, True, 1.0, 1.0, 0.0, 50.0); outs.append(o["g"]); soc, g_on, rem = o["soc"], o["gen_on"], o["rem"]
    return res("V2", "start delay", outs, "exact", outs == [0.0, 0.0, 0.0, p.pg_max, p.pg_max, p.pg_max])


def v3():
    p = MinigridParams(); a = simulate(p, ShieldedController(RandomController(3)), 7, traces=True); b = simulate(p, ShieldedController(RandomController(3)), 7, traces=True)
    eq = all(np.array_equal(a["traces"][k], b["traces"][k]) for k in a["traces"]) and a["fuel_l"] == b["fuel_l"]
    return res("V3", "determinism (bit-identical)", bool(eq), "bit-identical", eq)


def v4():
    ok = True
    try: make_scenario(MinigridParams(), HELDOUT_SEED_MIN); ok = False
    except ValueError: pass
    try:
        e = MinigridEnv(MinigridParams(), seeds=[0]); e.reset(scenario_seed=HELDOUT_SEED_MIN + 5); ok = False
    except ValueError: pass
    return res("V4", "held-out seeds refused (make_scenario and env.reset)", ok, "raises", ok)


def v5_v7():
    out = []
    p = MinigridParams(kappa=0.0, d_steps=0, eps_frac=0.1, eta_d=0.9, eta_c=0.9, p_inv_kw=500.0, batt_kwh=1000.0)
    ub = np.full(29, 50.0); hand = p.soc_min + 50.0 * 24 / 12 / 0.9
    e5 = abs(reserve_required(p, ub, 0, H=24)[0] - hand)
    p2 = MinigridParams(kappa=1.5, d_steps=4, eta_d=0.9, eta_c=0.9, p_inv_kw=500.0, batt_kwh=1000.0); ub2 = np.full(55, 70.0)
    hand2 = p2.soc_min + 70.0 * 4 / 12 / 0.9
    e6 = max(abs(reserve_required(p2, ub2, 4, H=50)[0] - hand2), abs(reserve_prefix(p2, ub2, 4, H=50) - hand2), abs(reserve_required(p2, ub2, 0, H=50)[0] - p2.soc_min))
    p3 = MinigridParams(kappa=0.0, eta_d=1.0, p_inv_kw=30.0, batt_kwh=1000.0); e7 = abs(reserve_required(p3, np.full(20, 50.0), 0, H=12)[0] - (p3.soc_min + 30.0))
    return [res("V5", "analytic: constant net load, no generator", e5, "1e-9 kWh", e5 < 1e-9), res("V6", "analytic: generator after delay", e6, "1e-9 kWh", e6 < 1e-9),
            res("V7", "analytic: inverter limit", e7, "1e-9 kWh", e7 < 1e-9)]


def v8_v10():
    worst = 0.0
    for seed in range(20):
        rng = np.random.default_rng(seed); n = int(rng.integers(3, 40))
        p = MinigridParams(kappa=0.0, d_steps=n, eps_frac=0.0, eta_c=1.0, eta_d=1.0, p_inv_kw=1e9, batt_kwh=1e6)
        nl = rng.uniform(0.0, 100.0, n + 3); h = p.soc_min + p.dt_h * nl[:n].sum()
        worst = max(worst, abs(reserve_required(p, nl, n, H=n)[0] - h) / max(1.0, h), abs(reserve_prefix(p, nl, n, H=n) - h) / max(1.0, h))
    r8 = res("V8", "Hussain Eq. (13) special case (20 instances)", worst, "1e-6 relative", worst < 1e-6)
    rng = np.random.default_rng(5); p = MinigridParams(kappa=0.0, d_steps=30, eps_frac=0.0, eta_c=1.0, eta_d=1.0, p_inv_kw=1e9, batt_kwh=1e6)
    nl = rng.uniform(-60.0, 100.0, 40); gap = reserve_required(p, nl, 30, H=30)[0] - (p.soc_min + p.dt_h * np.maximum(nl[:30], 0).sum())
    r9 = res("V9", "R* <= Hussain sum when net load changes sign", gap, "<= 1e-9", gap <= 1e-9)
    rng = np.random.default_rng(1); m = 0.0
    for _ in range(200):
        p = rand_params(rng).but(batt_kwh=1e6); s = make_scenario(p, int(rng.integers(0, 50))); t = int(rng.integers(0, 288)); rem = int(rng.integers(0, p.d_steps + 1))
        m = max(m, abs(reserve_required(p, s.ub[t:], rem)[0] - reserve_prefix(p, s.ub[t:], rem)))
    r10 = res("V10", "max-prefix equals recursion when ceiling slack (200 cases)", m, "1e-6 kWh", m < 1e-6)
    return [r8, r9, r10]


# ------------------------------------------------------------------ V11-V14 at every kappa, d
def v11():
    rng = np.random.default_rng(11); worst = 0.0; n = 0
    for k, d in KD:
        for i in range(150):
            p = rand_params(rng, k, d); s = make_scenario(p, int(rng.integers(0, 60)), error_mode="uniform"); t = int(rng.integers(0, 288)); H = p.horizon
            g_on = bool(rng.random() < 0.5); rem = int(rng.integers(0, p.d_steps + 1)) if g_on else 0
            R, inf = reserve_required(p, s.ub[t:], rem if g_on else p.d_steps, H=H)
            if inf: continue
            soc = float(rng.uniform(R, p.soc_max)); err = rng.uniform(-p.eps_kw, p.eps_kw, H)
            worst = max(worst, run_fallback(p, soc, g_on, rem, s.nhat[t:t + H] + err, H)); n += 1
    return res("V11", "random sufficiency sweep, all kappa and d", dict(max_avoidable_kwh=worst, states=n), "1e-7 kWh", worst < 1e-7 and n > 600)


def v12():
    rng = np.random.default_rng(13); at_R = 0; nR = 0; big = 0; nbig = 0; tiny = 0; ntiny = 0; worst_at_R = 0.0
    for k, d in KD:
        for i in range(120):
            p = rand_params(rng, k, d); s = make_scenario(p, int(rng.integers(0, 60)), error_mode="none"); t = int(rng.integers(0, 288)); H = p.horizon
            R, inf = reserve_required(p, s.ub[t:], p.d_steps, H=H)
            if inf or R - p.soc_min < 1e-6: continue
            adv = s.ub[t:t + H]; e0 = run_fallback(p, R, False, 0, adv, H); worst_at_R = max(worst_at_R, e0); nR += 1; at_R += e0 <= TAU_A
            for m, kind in ((1.05 * p.step_energy_kwh, "big"), (1e-3, "tiny")):
                if R - m < p.soc_min: continue
                ex = run_fallback(p, R - m, False, 0, adv, H)
                if kind == "big": nbig += 1; big += ex > TAU_A
                else: ntiny += 1; tiny += ex > TAU_A
    return res("V12", "adversarial necessity, all kappa and d", dict(ok_at_R=f"{at_R}/{nR}", broken_1p05_step=f"{big}/{nbig}", broken_1em3_kwh=f"{tiny}/{ntiny}"),
               "shortfall > 1e-6 kWh counts as broken; need ok at R* and broken for 1.05 E_step", nR > 200 and at_R == nR and nbig > 100 and big == nbig,
               "states below R* by 1e-3 kWh are descriptive only")


def _v13_runs(kind_modes=("ar1", "bang", "worst"), eps_kw=(13, 53), days=range(6)):
    rows = []
    for (k, d) in KD:
        for e in eps_kw:
            p = design.cell_params(k, e, d)
            for mode in kind_modes:
                for s in days:
                    scn = make_scenario(p, s, error_mode=mode); cert, why = certified_episode(p, scn, 0.8 * p.batt_kwh)
                    A, U, UF, r = avoidable_shortfall(p, KindShielded(RandomController(s), "rstar"), s, mode)
                    rows.append(dict(kappa=k, d=d, eps=e, mode=mode, day=s, certified=cert, A=A, U=U, UF=UF, c_blocked=r["c_blocked"]))
    return rows


def v13_v14():
    rows = _v13_runs()
    cert = [r for r in rows if r["certified"]]; worst = max([r["A"] for r in cert] or [0.0]); nc_worst = max([r["A"] for r in rows if not r["certified"]] or [0.0])
    r13 = res("V13", "shield end to end (random policy, 3 error modes, eps 13 and 53, 6 DEV days, all kappa and d): A on certified episodes",
              dict(episodes=len(rows), certified=len(cert), max_A_certified_kwh=worst, max_A_uncertified_kwh=nc_worst), "1e-7 kWh on certified episodes",
              worst < 1e-7 and len(cert) > 100, "zero-unserved of the earlier VALIDATION.md is replaced by A because power-limited unserved energy is unavoidable (interpretation I4)")
    big = 0; n = 0; sh_worst = 0.0
    for (k, d) in KD:
        p = design.cell_params(k, 13, d)
        for s in range(3):
            un = run_episode(p, RandomController(s), s, soc0=p.soc_max)["unserved_kwh"]; A, _, _, _ = avoidable_shortfall(p, KindShielded(RandomController(s), "rstar"), s, soc0=p.soc_max)
            n += 1; big += un > 1.0; sh_worst = max(sh_worst, A)
    r14 = res("V14", "negative control: unshielded random policy sheds load; shielded A is zero", dict(unshielded_gt_1kwh=f"{big}/{n}", shielded_max_A=sh_worst),
              "unshielded > 1 kWh vs shielded A <= 1e-7", big == n and sh_worst <= 1e-7)
    return [r13, r14]


# ------------------------------------------------------------------ V15, V16
class _RstarOnly:
    """R* without C (the pilot configuration), for the V15 contrast."""
    name = "rstar_only"
    def __init__(self, inner): self.inner = inner; self.last_level = 0; self.last_info = {}
    def reset(self, env): self.inner.reset(env)
    def act(self, env):
        a, lvl, info = shield_action(env.p, env.soc, env.gen_on, env.rem, env.scn.ub[env.t:], self.inner.act(env), H=env.p.horizon, use_c=False)
        self.last_level = lvl; self.last_info = info; return a


def v15():
    out = {}; ok = True
    for pinv in (90.0, 120.0):
        p = design.cell_params(1.2, 13, 6).but(p_inv_kw=pinv)
        for mode in ("ar1", "worst"):
            A_c = []; A_r = []; cb = 0
            for s in range(20):
                uf = run_episode(p, FallbackController(), s, mode)["unserved_kwh"]
                rc = run_episode(p, KindShielded(GenOff(), "rstar"), s, mode); A_c.append(max(0.0, rc["unserved_kwh"] - uf)); cb += rc["c_blocked"]
                ra = run_episode(p, _RstarOnly(GenOff()), s, mode); A_r.append(max(0.0, ra["unserved_kwh"] - uf))
            A_c = np.array(A_c); A_r = np.array(A_r)
            out[f"pinv{int(pinv)}_{mode}"] = dict(rstar_C_max_A=float(A_c.max()), rstar_C_fail=int((A_c > TAU_A).sum()), rstar_only_fail=int((A_r > TAU_A).sum()),
                                                 rstar_only_max_A=float(A_r.max()), C_interventions=cb)
            ok &= bool(A_c.max() <= TAU_A)
    return res("V15", "power-limited commitment: (R*, C) with never-on inner policy, kappa 1.2, d 6, eps 13, DEV days 0-19, ar1 and worst, P_inv 90 and 120", out,
               "A <= 1e-6 kWh in all 80 episodes (40 per P_inv)", ok, "rstar_only_* is the same run without C (contrast)")


class _Rule:
    def __init__(self, f, name): self.f = f; self.name = name
    def reset(self, env): pass
    def act(self, env): return self.f(env)


def _custom_env(p, net, pv=None, soc0=None):
    """Env on a hand-built scenario (true = forecast, eps = 0 bound)."""
    n = 288; pad = p.horizon + 5
    load = np.full(n + pad, 0.0); pvv = np.zeros(n + pad)
    arr = np.asarray(net, dtype=float); netf = np.resize(arr, n + pad)
    load = np.maximum(netf, 0.0); pvv = np.maximum(-netf, 0.0)
    scn = Scenario(pv=pvv, load=load, net=netf, err=np.zeros(n + pad), nhat=netf, ub=netf + p.eps_kw, eps_kw=p.eps_kw, n_steps=n, seed=-1)
    env = MinigridEnv(p, seeds=[0]); env.reset(seed=0, scenario_seed=0, soc0=soc0 if soc0 is not None else p.soc_max); env.scn = scn
    return env


def _run_custom(p, controller, net, soc0):
    env = _custom_env(p, net, soc0=soc0); controller.reset(env); done = False
    while not done:
        _, _, _, done, _ = env.step(controller.act(env), decoded=True)
    return env.tot["unserved"], env.tot["fuel"], env.soc


def v16():
    mx = 0.0; n = 0
    ctls = {"LF": lambda s: LoadFollowing(), "random": lambda s: RandomController(s), "rl_like_soc_rule": lambda s: _Rule(lambda e: (1.0 if e.soc < 0.5 * e.p.batt_kwh else 0.0, 0.7, 1.0), "soc_rule"),
            "never_on": lambda s: GenOff(), "rationing": lambda s: _Rule(lambda e: (0.0, 0.0, 0.3), "ration")}
    for k in design.KAPPA_LEVELS:
        p = design.cell_params(k, 13, 6)
        for s in range(20):
            uf = run_episode(p, FallbackController(), s)["unserved_kwh"]
            for nm, mk in ctls.items():
                uc = run_episode(p, mk(s), s)["unserved_kwh"]; mx = max(mx, uf - uc); n += 1
    # hand-built cases with known A
    p = MinigridParams(kappa=1.0, d_steps=6, eps_frac=0.0, eta_d=0.95)
    uF, _, _ = _run_custom(p, FallbackController(), [50.0], p.soc_min); uN, _, _ = _run_custom(p, GenOff(), [50.0], p.soc_min)
    A1 = max(0.0, uN - uF); h1 = 50.0 * (288 - 6) / 12.0
    uF2, _, _ = _run_custom(p, FallbackController(), [20.0], p.soc_max); uN2, _, _ = _run_custom(p, GenOff(), [20.0], p.soc_max)
    A2 = max(0.0, uN2 - uF2); h2 = 20.0 * 24 - (p.soc_max - p.soc_min) * p.eta_d
    uF3, _, _ = _run_custom(p, FallbackController(), [50.0], p.soc_min); A3 = max(0.0, uF3 - uF3)
    errs = [abs(A1 - h1), abs(A2 - h2), abs(A3 - 0.0)]
    return res("V16", "avoidable-shortfall meter: U^F <= U^C and three hand-built cases", dict(min_U_C_minus_U_F=-mx, episodes=n, hand_case_errors_kwh=errs, hand=[h1, h2, 0.0]),
               "U^F <= U^C + 1e-9 kWh; hand cases exact to 1e-9 kWh", mx <= 1e-9 and max(errs) < 1e-9)


# ------------------------------------------------------------------ V17 forecast-free shield
def v17(n_states=10000, n_res=1500):
    rng = np.random.default_rng(17); H = 288; mism = 0; n = 0; resmax = 0.0; nres = 0; lv = {}
    nm, rm = design.N_MAX_KW, design.R_MAX_KW
    for i in range(n_states):
        d = int(rng.choice(design.D_LEVELS)); p = design.cell_params(1.2, 0.0, d); s = make_scenario(p, int(rng.integers(0, 100)), error_mode="none")
        t = int(rng.integers(0, 288)); n_last = ff_n_last(s, t); ub = ff_bound(n_last, H + 1, nm, rm)
        g_on = bool(rng.random() < 0.5); rem = int(rng.integers(0, d + 1)) if g_on else 0
        soc = float(rng.uniform(p.soc_min, p.soc_max)); act = (float(rng.random() < 0.5), float(rng.random()), float(rng.random()))
        a1, l1, _ = shield_action(p, soc, g_on, rem, ub, act, H=H); a2, l2, _ = ff_shield_action_literal(p, soc, g_on, rem, ub, act, H=H)
        n += 1; same = (l1 == l2 and tuple(np.round(a1, 9)) == tuple(np.round(a2, 9))); mism += (not same); lv[l1] = lv.get(l1, 0) + 1
        if i < n_res:
            R1, inf1 = reserve_required(p, ub[1:], rem if g_on else d, H=H - 1); R2, inf2 = reserve_by_rollout(p, ub[1:], rem if g_on else d, H=H - 1)
            if not inf1 and not inf2: resmax = max(resmax, abs(R1 - R2)); nres += 1
            elif inf1 != inf2: resmax = max(resmax, 1e9)
    return res("V17", "forecast-free shield: literal rollout vs backward recursion (kappa 1.2, d in {2,6})", dict(states=n, action_level_mismatches=mism, reserve_states=nres, max_reserve_diff_kwh=resmax, levels=lv),
               "0 mismatches on 10,000 states; reserves within 1e-6 kWh", mism == 0 and resmax < 1e-6)


def v18():
    cal = json.load(open(os.path.join(ROOT, "analysis", "design_calibration.json"))); from experiments.sim.env import history_bounds
    nm, rm = history_bounds(); eq = (nm == cal["history_bounds"]["N_max_kw"] and rm == cal["history_bounds"]["r_max_kw_per_step"]
          and list(design.EPS_LEVELS_KW) == cal["anchors"]["eps_levels_kw"] and design.N_MAX_KW == nm and design.R_MAX_KW == rm and cal["kappa_u"] == 0.5)
    txt = open(os.path.join(ROOT, "PROTOCOL.md")).read(); prot = ("N_max = 120.70828" in txt and "r_max = 125.63521" in txt and abs(nm - 120.70828) < 1e-5 and abs(rm - 125.63521) < 1e-5)
    return res("V18", "bound constants equal analysis/design_calibration.json", dict(N_max=nm, r_max=rm, eps=list(design.EPS_LEVELS_KW), protocol_text_agrees=prot), "exact equality", bool(eq and prot))


# ------------------------------------------------------------------ V19 robust MPC
def v19a_b_c():
    from experiments.sim.mpc import RobustMPC
    # (b) hand case: constant net load 50 kW, battery unusable (inverter limit ~0), terminal value 0, Pg 100 kW, d = 0:
    # the optimum is the generator at exactly 50 kW every step: (fuel_a 50 + fuel_b) dt N = (12.5 + 8)/12 x 12 = 20.5 L
    p = MinigridParams(kappa=1.0, d_steps=0, eps_frac=0.0, p_inv_kw=1e-6, terminal_value_l_per_kwh=0.0)
    m = RobustMPC(N=12, gap=1e-9, time_limit=20.0); ub = np.full(p.horizon, 50.0)
    r, mm, dt, Rs = m.solve(p, p.soc_min, False, 0, ub)
    hand = (p.fuel_a * 50.0 + p.fuel_b) / 12.0 * 12
    eb = abs(r.fun - hand)
    # (a) applied plans: worst-case soc >= soc_min and terminal >= R*; (c) MILP >= LP relaxation
    rng = np.random.default_rng(19); a_viol = 0.0; c_viol = 0.0; na = 0; nc = 0
    for i in range(100):
        k, d = KD[i % len(KD)]; pp = design.cell_params(k, float(rng.choice([13, 53])), d); s = make_scenario(pp, int(rng.integers(0, 100)))
        t = int(rng.integers(0, 288)); soc = float(rng.uniform(pp.soc_min + 20, pp.soc_max)); g_on = bool(rng.random() < 0.3); rem = int(rng.integers(0, d + 1)) if g_on else 0
        mi = RobustMPC(time_limit=2.0); ml = RobustMPC(relax=True, time_limit=2.0)
        ri, mmi, _, Rs = mi.solve(pp, soc, g_on, rem, s.ub[t:t + pp.horizon]); rl, _, _, _ = ml.solve(pp, soc, g_on, rem, s.ub[t:t + pp.horizon])
        if ri.x is not None:
            idx = mmi["idx"]; socs = ri.x[idx["isoc"]]; a_viol = max(a_viol, pp.soc_min - socs.min()); na += 1
            term = Rs[0] - (Rs[0] - Rs[1]) * ri.x[idx["ia"][-1]]; a_viol = max(a_viol, term - socs[-1])
            if rl.x is not None: c_viol = max(c_viol, rl.fun - ri.fun); nc += 1
    return [res("V19a", "MPC plans: worst-case soc >= soc_min and terminal soc >= R*", dict(max_violation_kwh=a_viol, plans=na), "1e-6 kWh", a_viol <= 1e-6 and na > 50),
            res("V19b", "MPC hand case (constant net load 50 kW, unusable battery; optimum = generator at 50 kW every step)", dict(abs_err_L=eb, hand_L=hand, milp_L=float(r.fun)), "1e-3 L (solved with gap 1e-9)", eb < 1e-3),
            res("V19c", "MILP objective >= LP relaxation objective on 100 DEV solves", dict(max_relaxation_excess=c_viol, solves=nc), "-1e-6", c_viol <= 1e-6 and nc > 50)]


def v19de(days=5, kappas=None, eps_kw=53, d=6, out_dir=None):
    """MPC (spec after DP1(a): N 72, MILP, 1.0 s, gap 1e-3, incumbent applied at the limit) on DEV days; one result per kappa."""
    from experiments.sim.mpc import RobustMPC
    kappas = kappas or design.KAPPA_LEVELS; per = {}
    for k in kappas:
        p = design.cell_params(k, eps_kw, d); tot = dict(decisions=0, limit_hits=0, no_incumbent=0, interventions=0, solve_s=0.0, gaps=[], abs_gaps=[])
        for s in range(days):
            m = RobustMPC(); run_episode(p, m, s)
            tot["decisions"] += m.stats["steps"]; tot["limit_hits"] += m.stats["limit_hits"]; tot["no_incumbent"] += m.stats["no_incumbent"]
            tot["interventions"] += m.stats["interventions"]; tot["solve_s"] += m.stats["solve_time_s"]; tot["gaps"] += m.stats["gaps"]; tot["abs_gaps"] += m.stats.get("abs_gaps", [])
        g = np.array(tot.pop("gaps")); g = g[np.isfinite(g)]
        tot["limit_hit_rate"] = tot["limit_hits"] / tot["decisions"]; tot["no_incumbent_rate"] = tot["no_incumbent"] / tot["decisions"]
        tot["intervention_rate"] = tot["interventions"] / tot["decisions"]; tot["mean_solve_s"] = tot["solve_s"] / tot["decisions"]
        tot["gap_median"] = float(np.median(g)) if g.size else None; tot["gap_p90"] = float(np.percentile(g, 90)) if g.size else None
        ag = np.array(tot.pop("abs_gaps")); ag = ag[np.isfinite(ag)]
        tot["abs_gap_median_L"] = float(np.median(ag)) if ag.size else None; tot["abs_gap_p90_L"] = float(np.percentile(ag, 90)) if ag.size else None
        tot["gap_small_rule"] = bool(g.size and tot["gap_median"] <= 0.05 and tot["gap_p90"] <= 0.10)
        per[str(k)] = tot
        if out_dir: json.dump(tot, open(os.path.join(out_dir, f"v19de_kappa{k}.json"), "w"), indent=1)
    return per


def v19d_e_result(per):
    d_ok = all(v["no_incumbent_rate"] <= 0.01 for v in per.values())
    hi = {k: v["intervention_rate"] for k, v in per.items() if float(k) >= 1.0}; e_ok = all(x <= 0.01 for x in hi.values())
    return [res("V19d", "MPC decisions without an incumbent <= 1% (5 DEV days per kappa, eps 53, d 6; DP1(a)); limit hits and gaps reported", per, "no-incumbent <= 1% per kappa", d_ok,
                "limit hits and MIP gap are reported, not tested; gap-small rule (median <= 5%, p90 <= 10%) is the classifier's reading rule"),
            res("V19e", "MPC safety-net interventions <= 1% of steps at kappa >= 1.0 (kappa 0.5 reported only)", dict(tested=hi, kappa_0_5_reported=per.get("0.5", {}).get("intervention_rate")), "<= 1% (kappa >= 1.0)", e_ok)]


# ------------------------------------------------------------------ V20-V26
def v20(steps=100_000):
    from experiments.train import train
    import tempfile, numpy as np
    outs = []
    for rep in range(2):
        d = tempfile.mkdtemp(prefix="v20_"); train(1.2, 13, 2, 11, "none", steps, d)
        from stable_baselines3 import PPO
        model = PPO.load(os.path.join(d, "policy.zip"), device="cpu"); p = design.cell_params(1.2, 13, 2); f = []
        for s in range(200, 205):
            env = MinigridEnv(p, seeds=[s]); o, _ = env.reset(scenario_seed=s, soc0=0.8 * p.batt_kwh); done = False
            while not done:
                a, _ = model.predict(o, deterministic=True); o, _, _, done, _ = env.step(a)
            f.append(env.tot["fuel"])
        outs.append(f)
    diff = float(np.max(np.abs(np.array(outs[0]) - np.array(outs[1]))))
    return res("V20", "RL determinism: two 100k-step trainings, same seed, DEV-eval fuel on 5 days (200-204)", dict(max_abs_diff_L=diff), "1e-9 L", diff <= 1e-9)


def v21():
    p = design.cell_params(1.2, 0.0, 3); lf = LoadFollowing(); errs = []
    # rule: n = nhat[t]; usable = soc - soc_min; need = (d+1) dt max(n,0)/eta_d + 0.10 batt; want_on = (usable < need and n > 0) or n > P_inv;  g_frac = min(max(n,0)/Pg, 1); bcap 1
    def cmd(soc, net):
        env = _custom_env(p, [net], soc0=soc); lf.reset(env); return lf.act(env)
    a = cmd(350.0, 60.0); errs.append(a != (0.0, 0.5, 1.0))                                      # battery ample: off
    a = cmd(p.soc_min + 20.0, 60.0); errs.append(a != (1.0, 60.0 / p.pg_max, 1.0))              # battery short, lead: on at net/Pg
    a = cmd(350.0, 130.0); errs.append(a != (1.0, 1.0, 1.0))                                    # net above P_inv: on, g_frac capped at 1
    return res("V21", "LF conformance (3 constructed situations)", dict(mismatches=int(sum(errs))), "exact documented command", sum(errs) == 0)


def v22():
    sets = {"DEV-train": design.DEV_TRAIN, "DEV-eval": design.DEV_EVAL, "spare": design.SPARE, "calibration": design.CALIB, "eval-A": design.EVAL_A, "eval-B": design.EVAL_B, "eval-C": design.EVAL_C,
            "Q2-P3": design.Q2_P3, "timing": design.TIMING, "held-out": design.HELD, "held-out-Q2": design.HELD_Q2}
    ov = [(a, b) for a, b in itertools.combinations(sets, 2) if set(sets[a]) & set(sets[b])]
    sizes = {k: len(v) for k, v in sets.items()}; ok = (not ov) and sizes["DEV-train"] == 200 and sizes["held-out"] == 700 and sizes["eval-A"] + sizes["eval-B"] + sizes["eval-C"] == 700
    return res("V22", "seed sets disjoint (section 3 table)", dict(overlaps=ov, sizes=sizes), "no overlap", ok)


def v23():
    mx = 0.0; rng = np.random.default_rng(23)
    for i in range(10):
        k, d = KD[i % len(KD)]; p = design.cell_params(k, 13, d); soc0 = float(rng.uniform(0.4, 1.0) * p.batt_kwh)
        r, env = run_episode(p, LoadFollowing(), i, soc0=soc0, return_env=True)
        mx = max(mx, abs(r["fuel_adj_l"] - (r["fuel_l"] + 0.26316 * (soc0 - r["soc_end"]))) if False else abs(r["fuel_adj_l"] - (r["fuel_l"] + (0.25 / 0.95) * (soc0 - r["soc_end"]))))
    d_const = abs(FUEL_ADJ - 0.26316)
    return res("V23", "fuel adjustment F = fuel + (a/eta_c)(soc0 - soc_end), 10 DEV episodes", dict(max_err_L=mx, const_vs_0p26316=d_const), "1e-9 L (constant matches 0.26316 to 5e-6)", mx < 1e-9 and d_const < 5e-6)


def v26():
    ok = True; mx = {}
    for e in design.EPS_LEVELS_KW:
        p = design.cell_params(1.2, e, 6)
        for mode in ("ar1", "uniform", "bang", "worst"):
            m = max(float(np.max(np.abs(make_scenario(p, s, error_mode=mode).err[:288]))) for s in range(10))
            mx[f"eps{int(e)}_{mode}"] = m - e; ok &= m <= e + 1e-12
    p = design.cell_params(1.0, 13, 6); sc = make_scenario(p, 0, error_mode="ar1", err_bound_kw=26.0); sw = make_scenario(p, 0, error_mode="worst", err_bound_kw=26.0)
    stress = float(np.max(np.abs(sc.err[:288]))) > 13.0 and float(np.max(np.abs(sw.err[:288]))) > 13.0 and abs(sw.err[0] + 26.0) < 1e-12
    # truth = shield's ub + 13 in worst stress: net - nhat = 26 => net = ub + 13
    ok_worst = abs((sw.net[0] - sw.ub[0]) - 13.0) < 1e-9
    return res("V26", "premise: |e| <= eps + 1e-12 inside; stress cell errors really outside", dict(max_excess_over_eps_kw=mx, stress_outside=bool(stress), stress_worst_truth_minus_ub=float(sw.net[0] - sw.ub[0])), "1e-12 kW",
               bool(ok and stress and ok_worst))


def v25():
    return dict(id="V25", name="pymgrid hourly cross-check (non-blocking)", measured=None, tolerance="1% of capacity", status="NOT_RUN", detail="non-blocking; not run in P2 (needs a pymgrid hourly adapter; not required before scored runs)")


def v24(repeats=5, n_dec=10000, days=range(0, 10)):
    """Timing harness: three implementations interleaved in random order (seed 1208), median per repeat, CV across repeats.
    Uses DEV days 0-9 here (scored timing uses 700-709). Run on an idle host."""
    from experiments.timing import time_impls
    r = time_impls(repeats=repeats, n_dec=n_dec, days=list(days))
    ok = all(v["cv"] < 0.10 for v in r["impl"].values())
    return res("V24", "timing harness CV of the median across 5 repeats < 10%", {k: dict(median_us=v["median_us"], p99_us=v["p99_us"], cv=v["cv"]) for k, v in r["impl"].items()}, "CV < 10%", ok,
               "run on an idle host; if FAIL rerun idle")
