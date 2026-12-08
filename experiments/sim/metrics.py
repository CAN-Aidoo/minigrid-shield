"""Outcome metrics defined in PROTOCOL section 2: avoidable shortfall A, certified-episode population, fuel adjustment, give-back,
Q2 tightness replay. Pure functions; no scored data."""
import numpy as np
from .params import MinigridParams
from .plant import plant_step
from .reserve import reserve_required, shield_action, FALLBACK_ACTION
from .env import MinigridEnv
from .driver import simulate
from .controllers import FallbackController

TAU_A = 1e-6                       # kWh
FUEL_ADJ = 0.25 / 0.95             # L per kWh of stored energy (a / eta_c); PROTOCOL section 2
SOC0_FRAC = 0.80                   # evaluation initial SoC (interpretation I1, see PLAN.md): simulate()'s default


def adjusted_fuel(p, fuel_l, soc0, soc_end):
    """F = fuel + (a/eta_c) (soc0 - soc_end); a and eta_c from the params of the run."""
    return fuel_l + (p.fuel_a / p.eta_c) * (soc0 - soc_end)


def run_episode(p, controller, seed, error_mode="ar1", soc0=None, err_bound_kw=None, n_days=1, return_env=False):
    """One episode; returns dict with unserved, fuel, adjusted fuel, starts, interventions, c_blocked, controller time."""
    import time
    soc0 = SOC0_FRAC * p.batt_kwh if soc0 is None else soc0
    env = MinigridEnv(p, seeds=[seed], n_days=n_days, error_mode=error_mode, err_bound_kw=err_bound_kw)
    env.reset(seed=seed, scenario_seed=seed, soc0=soc0)
    controller.reset(env)
    done = False; t_ctl = 0.0; interv = 0; cb = 0; cc = 0
    while not done:
        t0 = time.perf_counter(); a = controller.act(env); t_ctl += time.perf_counter() - t0
        lvl = getattr(controller, "last_level", 0); info = getattr(controller, "last_info", {}) or {}
        interv += int(lvl > 0); cb += int(bool(info.get("c_blocked"))); cc += int(bool(info.get("fallback_cannot_certify")))
        _, _, _, done, _ = env.step(a, decoded=True)
    out = dict(unserved_kwh=float(env.tot["unserved"]), fuel_l=float(env.tot["fuel"]), starts=int(env.tot["starts"]),
               soc0=float(soc0), soc_end=float(env.soc), fuel_adj_l=float(adjusted_fuel(p, env.tot["fuel"], soc0, env.soc)),
               interventions=interv, c_blocked=cb, cannot_certify=cc, controller_time_s=t_ctl, steps=int(env.tot["steps"]))
    return (out, env) if return_env else out


def avoidable_shortfall(p, controller, seed, error_mode="ar1", soc0=None, err_bound_kw=None, u_fallback=None):
    """A = max(0, U_ctrl - U_F); F is run from the same initial state (t=0, soc0, generator off) on the same day and true series.
    Returns (A, U_ctrl, U_F, run dict)."""
    r = run_episode(p, controller, seed, error_mode, soc0, err_bound_kw)
    if u_fallback is None:
        u_fallback = run_episode(p, FallbackController(), seed, error_mode, soc0, err_bound_kw)["unserved_kwh"]
    return max(0.0, r["unserved_kwh"] - u_fallback), r["unserved_kwh"], u_fallback, r


def certified_episode(p, scn, soc0, eps_check=True):
    """Population membership (PROTOCOL section 2): decided from forecasts and parameters only.
    (i) |e_k| <= eps at every step of the episode; (ii) R*(gen off) <= soc_max (not clipped) at every step of the day;
    (iii) soc0 >= R*_0; (iv) C is satisfiable at t = 0: the fallback candidate certifies at t = 0 from (soc0, generator off).
    Returns (bool, reasons dict)."""
    n = scn.n_steps
    reasons = {}
    reasons["errors_inside_eps"] = bool(np.max(np.abs(scn.err[:n])) <= scn.eps_kw + 1e-12) if eps_check else True
    feas = True; R0 = None
    for t in range(n):
        R, inf = reserve_required(p, scn.ub[t:], p.d_steps, H=p.horizon)
        if t == 0: R0 = R
        if inf: feas = False; break
    reasons["R_feasible_all_steps"] = feas
    reasons["soc0_ge_R0"] = bool(R0 is not None and soc0 >= R0 - 1e-9)
    _, lvl, info = shield_action(p, soc0, False, 0, scn.ub, FALLBACK_ACTION, H=p.horizon)
    reasons["C_satisfiable_t0"] = not info.get("fallback_cannot_certify", False)
    return all(reasons.values()), reasons


# ---------------------------------------------------------------- Q2 tightness replay (PROTOCOL 5.2)
def _replay_unserved(p, soc, gen_on, rem, truth, H):
    u = 0.0
    for k in range(H):
        x = truth[k]
        o = plant_step(p, soc, gen_on, rem, True, 1.0, 1.0, max(-x, 0.0), max(x, 0.0))
        u += o["unserved"] * p.dt_h
        soc, gen_on, rem = o["soc"], o["gen_on"], o["rem"]
    return u


def q2_states(p, scn, stride=3):
    """Generator states {off: rem = d after command; starting: rem = ceil(d/2); on: rem = 0} x every `stride`-th step."""
    for t in range(0, scn.n_steps, stride):
        for name, (g_on, rem) in (("off", (False, p.d_steps)), ("starting", (True, int(np.ceil(p.d_steps / 2)))), ("on", (True, 0))):
            yield t, name, g_on, rem


def q2_day(p, scn, stride=3, deltas=None):
    """For each state: replay F for H steps under truth = ub (error mode worst) from soc = R* and from R* - delta.
    A state is testable if R* is feasible (not clipped) and R* - 1.05 E_step >= soc_min. Breaks if
    unserved(R* - delta) > unserved(R*) + TAU_A. Returns dict of counts and per-state slack info."""
    deltas = deltas or {"decision": 1.05 * p.step_energy_kwh, "descriptive": 1e-3}
    H = p.horizon; res = dict(n_states=0, testable=0, excluded_infeasible=0, excluded_floor=0, broke={k: 0 for k in deltas}, survived=[])
    for t, name, g_on, rem in q2_states(p, scn, stride):
        res["n_states"] += 1
        ub = scn.ub[t:t + H]
        R, inf = reserve_required(p, ub, rem if g_on else p.d_steps, H=H)
        if inf: res["excluded_infeasible"] += 1; continue
        if R - 1.05 * p.step_energy_kwh < p.soc_min: res["excluded_floor"] += 1; continue
        res["testable"] += 1
        base = _replay_unserved(p, R, g_on, rem, ub, H)
        for k, dl in deltas.items():
            if _replay_unserved(p, R - dl, g_on, rem, ub, H) > base + TAU_A: res["broke"][k] += 1
            elif k == "decision": res["survived"].append((t, name))
    return res
