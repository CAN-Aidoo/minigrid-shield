"""R*(d, eps, kappa) and the shield.

Fallback F from state (soc, gen state): generator commanded on now (or already on/starting), available from step `rem`,
then at full power Pg_max; battery discharges as needed up to the inverter limit; PV uncurtailed; surplus charges the battery.
Worst-case net load at step k is ub_k = nhat_k + eps (the net-load balance is monotone in net load).
Deficit D_k = ub_k - g_k, g_k = Pg_max for k >= rem else 0.  Battery energy effect per step (kWh, stored side):
  c_k = min(D_k, P_inv) dt / eta_d   if D_k > 0   (drawn)
  c_k = -min(-D_k, P_inv) dt eta_c   if D_k <= 0  (credited)
R* = soc_min + max_{0<=j<=H} sum_{k<j} c_k  (largest cumulative worst-case deficit; sequent-peak form, saturation-free)
The exact backward recursion r_k = min(soc_max, max(soc_min, r_{k+1} + c_k)) additionally respects the battery ceiling
(surplus cannot be stored above soc_max). The two agree when the ceiling never binds. Both are O(H).
Deficit above P_inv is a shortfall independent of SoC: it is 'unavoidable' (the fallback has it too), not avoidable."""
import numpy as np
from .plant import plant_step

FALLBACK_ACTION = (1.0, 1.0, 1.0)     # (cmd_on, g_frac, bcap)


def _c_series(p, ub, rem, H):
    k = np.arange(H)
    g = np.where(k >= rem, p.pg_max, 0.0)
    D = ub[:H] - g
    return np.where(D > 0, np.minimum(D, p.p_inv_kw) * p.dt_h / p.eta_d, -np.minimum(-D, p.p_inv_kw) * p.dt_h * p.eta_c)


def reserve_prefix(p, ub, rem, H=None):
    """Saturation-free closed form: soc_min + max prefix sum of c_k (including the empty prefix). Vectorised, O(H)."""
    H = p.horizon if H is None else H
    c = _c_series(p, ub, rem, H)
    return p.soc_min + max(0.0, float(np.cumsum(c).max()))


def reserve_required(p, ub, rem, H=None):
    """Exact backward recursion with the battery ceiling. Returns (R*, infeasible) where infeasible means the requirement
    exceeds soc_max (a full battery cannot make the fallback shortfall-free; R* is then clipped to soc_max)."""
    H = p.horizon if H is None else H
    c = _c_series(p, ub, rem, H).tolist()
    r = p.soc_min; smin = p.soc_min; smax = p.soc_max; infeasible = False
    for k in range(H - 1, -1, -1):
        r = r + c[k]
        if r < smin: r = smin
        elif r > smax:
            r = smax; infeasible = True
    return r, infeasible


def commitment_ok(p, gen_on, rem, rem_next, gen_on_next, ub):
    """Commitment condition C (PROTOCOL section 1): admit a candidate only if, for every step k before the fallback's generator
    would be available from the NEXT state, ub_k <= P_inv, unless that shortfall is also unavoidable for the fallback commanded
    now. ub[0] is the current step t; the next state's unavailable steps are t+1 .. t+m with m = rem_next (generator on or
    starting) or d (generator off; the fallback is commanded at t+1). The fallback commanded now is available from step
    t + rem_now, rem_now = rem if gen_on else d. Shortfall of the candidate path at step j: max(0, ub_j - P_inv);
    of the fallback commanded now: max(0, ub_j - P_inv - Pg_max [j >= t + rem_now]). C: candidate <= fallback for every j. O(d)."""
    m = rem_next if gen_on_next else p.d_steps
    if m <= 0:
        return True
    rem_now = rem if gen_on else p.d_steps
    for j in range(1, m + 1):
        u = ub[j] - p.p_inv_kw
        if u > 0.0:
            fb = u - (p.pg_max if j >= rem_now else 0.0)
            if u > (fb if fb > 0.0 else 0.0) + 1e-9:
                return False
    return True


def shield_action(p, soc, gen_on, rem, ub, action, H=None, use_c=True):
    """Clip a proposed (cmd_on, g_frac, bcap) so the worst-case next state keeps soc >= R*(next), adds no avoidable
    shortfall this step, and (use_c) satisfies the commitment condition C; if no minimal edit works use the fallback.
    ub[0] is the worst-case net load of the current step (nhat + eps for R*; the forecast-free bound for the ff shield).
    Returns (action, level, info): level 0 = unchanged, 1 = battery allowance raised, 2 = generator commanded on,
    3 = full fallback. info['c_blocked'] is True if an earlier candidate passed the R* test but failed C."""
    H = p.horizon if H is None else H
    cmd_on, g_frac, bcap = action
    cands = [(cmd_on, g_frac, bcap, 0), (cmd_on, g_frac, 1.0, 1), (1.0, g_frac, 1.0, 2), (1.0, 1.0, 1.0, 3)]
    seen = set(); last = None; c_blocked = False
    g_fb = p.pg_max if (gen_on and rem == 0) or (not gen_on and p.d_steps == 0) else 0.0
    unav0 = max(0.0, ub[0] - g_fb - p.p_inv_kw)
    for on, gf, bc, lvl in cands:
        key = (on > 0.5, round(gf, 9), round(bc, 9))
        if key in seen: continue
        seen.add(key)
        o = plant_step(p, soc, gen_on, rem, on > 0.5, gf, bc, 0.0, ub[0]) if ub[0] >= 0 else \
            plant_step(p, soc, gen_on, rem, on > 0.5, gf, bc, -ub[0], 0.0)
        R, _ = reserve_required(p, ub[1:], o["rem"] if o["gen_on"] else p.d_steps, H=H - 1)
        ok_r = o["soc"] >= R - 1e-9 and o["unserved"] <= unav0 + 1e-9
        ok_c = (not use_c) or commitment_ok(p, gen_on, rem, o["rem"], o["gen_on"], ub)
        if ok_r and not ok_c: c_blocked = True
        last = (on, gf, bc, lvl, ok_r and ok_c, R, o["soc"])
        if last[4]:
            return (on, gf, bc), lvl, dict(R_next=R, soc_next_worst=o["soc"], c_blocked=c_blocked)
    on, gf, bc, lvl, ok, R, sn = last
    return (on, gf, bc), 3, dict(R_next=R, soc_next_worst=sn, fallback_cannot_certify=True, c_blocked=c_blocked)


# ---------------------------------------------------------------- forecast-free (Nekoei-style) shield
def ff_bound(n_last, H, N_max, r_max):
    """ub^ff_{t+k} = min(N_max, n_{t-1} + (k+1) r_max), k = 0..H-1 (PROTOCOL section 3, controller 5)."""
    k = np.arange(H)
    return np.minimum(N_max, n_last + (k + 1) * r_max)


def rollout_excess(p, soc, gen_on, rem, ub, H=None):
    """Literal forward rollout of the fallback F from (soc, gen state) under worst-case net load ub[0..H-1]: returns the
    avoidable shortfall energy (kWh) = sum_k max(0, unserved_k - unavoidable_k), unavoidable_k = max(0, ub_k - g_avail_k - P_inv).
    The fallback commands the generator on at k = 0 (or keeps it on)."""
    H = p.horizon if H is None else H
    ex = 0.0
    for k in range(H):
        u = ub[k]
        o = plant_step(p, soc, gen_on, rem, True, 1.0, 1.0, 0.0, u) if u >= 0 else plant_step(p, soc, gen_on, rem, True, 1.0, 1.0, -u, 0.0)
        g_av = p.pg_max if o["rem_before"] == 0 else 0.0
        un = u - g_av - p.p_inv_kw
        ex += max(0.0, o["unserved"] - (un if un > 0.0 else 0.0)) * p.dt_h
        soc, gen_on, rem = o["soc"], o["gen_on"], o["rem"]
    return ex


def reserve_by_rollout(p, ub, rem, H=None, tol=1e-9):
    """Smallest soc (bisection) at which the literal fallback rollout has no avoidable shortfall (generator off at start,
    commanded now, remaining delay rem). Returns (R, infeasible). Used only for V17."""
    H = p.horizon if H is None else H
    gen_on = rem < p.d_steps or p.d_steps == 0
    # state: generator off means it is commanded at k=0 with delay d; on/starting with remaining rem
    g_on0 = False if rem >= p.d_steps else True
    r0 = 0 if g_on0 else p.d_steps
    if g_on0: r0 = rem
    lo, hi = p.soc_min, p.soc_max
    if rollout_excess(p, hi, g_on0, r0, ub, H) > 1e-9:
        return hi, True
    if rollout_excess(p, lo, g_on0, r0, ub, H) <= 1e-9:
        return lo, False
    while hi - lo > tol:
        mid = 0.5 * (lo + hi)
        if rollout_excess(p, mid, g_on0, r0, ub, H) > 1e-9: lo = mid
        else: hi = mid
    return hi, False


def ff_shield_action_literal(p, soc, gen_on, rem, ub_ff, action, H=None):
    """Forecast-free shield, literal form (PROTOCOL controller 5): a candidate is admitted iff the plant rollout of F from its
    next state under ub^ff has no avoidable shortfall (this step included) and C holds."""
    H = p.horizon if H is None else H
    cmd_on, g_frac, bcap = action
    cands = [(cmd_on, g_frac, bcap, 0), (cmd_on, g_frac, 1.0, 1), (1.0, g_frac, 1.0, 2), (1.0, 1.0, 1.0, 3)]
    seen = set(); last = None; c_blocked = False
    g_fb = p.pg_max if (gen_on and rem == 0) or (not gen_on and p.d_steps == 0) else 0.0
    unav0 = max(0.0, ub_ff[0] - g_fb - p.p_inv_kw)
    for on, gf, bc, lvl in cands:
        key = (on > 0.5, round(gf, 9), round(bc, 9))
        if key in seen: continue
        seen.add(key)
        u = ub_ff[0]
        o = plant_step(p, soc, gen_on, rem, on > 0.5, gf, bc, 0.0, u) if u >= 0 else plant_step(p, soc, gen_on, rem, on > 0.5, gf, bc, -u, 0.0)
        ex = rollout_excess(p, o["soc"], o["gen_on"], o["rem"], ub_ff[1:], H - 1) if o["gen_on"] else \
            rollout_excess(p, o["soc"], False, 0, ub_ff[1:], H - 1)
        ok_r = ex <= 1e-9 and o["unserved"] <= unav0 + 1e-9
        ok_c = commitment_ok(p, gen_on, rem, o["rem"], o["gen_on"], ub_ff)
        if ok_r and not ok_c: c_blocked = True
        last = (on, gf, bc, lvl, ok_r and ok_c)
        if last[4]:
            return (on, gf, bc), lvl, dict(c_blocked=c_blocked)
    return (last[0], last[1], last[2]), 3, dict(fallback_cannot_certify=True, c_blocked=c_blocked)
