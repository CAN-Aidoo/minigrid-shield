"""Robust MPC (PROTOCOL section 3, controller 7): receding horizon 72 steps, re-solved every step, MILP (generator on/off with
start delay and minimum load) by HiGHS via scipy.optimize.milp, time limit 1.0 s, relative gap 1e-3. Constraints under the worst case
ub = nhat + eps (the same bound as R*): battery dynamics with efficiencies and inverter limit, soc_min <= soc <= soc_max,
unserved energy allowed with the reward's penalty (5 L/kWh), terminal soc_72 >= R*(ub[t+72:], rem_end). Objective: the RL reward
over the horizon (fuel + 5 x unserved - 0.30 x terminal stored-energy change). The first action goes through the (R*, C) shield.
DP1(a) (PROTOCOL Deviations 2026-12-08): at the time limit with a feasible incumbent the incumbent's first action is applied; the
(R*, C)-shielded fallback is applied only when no incumbent exists (counted). The final relative MIP gap of every decision is logged.

Variables per step k=0..N-1: g (generator kW), pd, pc (battery AC kW), uns (unserved kW), s (dump kW), u (generator commanded on,
binary), y (start-up indicator), a (generator available; integral by construction); soc_0..soc_N.
Availability: a_k = 1 iff u_k = 1 and no start (y_s = 1) in s = k-d+1..k; the start in history is at step -(d - rem). Output: pg_min a_k <= g_k <= pg_max a_k. Fuel: (fuel_a g_k + fuel_b u_k) dt.
Terminal: soc_N >= R_off - (R_off - R_on) a_{N-1}, R_off = R*(ub[N:], rem = d), R_on = R*(ub[N:], rem = 0)  (conservative when the
generator is still starting at the end of the plan). The terminal rem input that PROTOCOL writes as `rem` is therefore interpreted
as the generator's state at the end of the plan (see PLAN.md, interpretation I2)."""
import numpy as np
import scipy.sparse as sps
from scipy.optimize import milp, LinearConstraint, Bounds
import time
from .reserve import reserve_required, shield_action, FALLBACK_ACTION


class RobustMPC:
    name = "robust_mpc"

    def __init__(self, N=72, time_limit=1.0, gap=1e-3, relax=False, offset=0.0):
        self.offset = offset; self.N = N; self.time_limit = time_limit; self.gap = gap; self.relax = relax
        self.stats = dict(solves=0, limit_hits=0, no_incumbent=0, interventions=0, steps=0, solve_time_s=0.0, c_blocked=0, gaps=[], abs_gaps=[])
        self.last_level = 0; self.last_plan = None; self.last_info = {}

    def reset(self, env):
        self.stats = dict(solves=0, limit_hits=0, no_incumbent=0, interventions=0, steps=0, solve_time_s=0.0, c_blocked=0, gaps=[], abs_gaps=[])
        self.last_plan = None

    # ---- model
    def build(self, p, soc, gen_on, rem, ub):
        N = self.N; dt = p.dt_h; d = p.d_steps
        ig, ipd, ipc, iun, isd, iu, ia, iy = (np.arange(N) + i * N for i in range(8))
        isoc = 8 * N + np.arange(N + 1)
        nv = 9 * N + 2
        c = np.zeros(nv); c[nv - 1] = self.offset
        c[ig] = p.fuel_a * dt; c[iu] = p.fuel_b * dt; c[iun] = p.voll_l_per_kwh * dt
        c[isoc[N]] = -p.terminal_value_l_per_kwh
        rows = []; cols = []; vals = []; lo = []; hi = []
        r = 0
        def add(cs, vs, l, h):
            nonlocal r
            rows.extend([r] * len(cs)); cols.extend(cs); vals.extend(vs); lo.append(l); hi.append(h); r += 1
        u_prev = 1.0 if gen_on else 0.0
        s_hist = -(d - rem) if (gen_on and d - rem >= 1) else None     # step at which the current start was commanded
        for k in range(N):
            add([ig[k], ipd[k], iun[k], ipc[k], isd[k]], [1, 1, 1, -1, -1], ub[k], ub[k])          # bus balance
            add([isoc[k + 1], isoc[k], ipd[k], ipc[k]], [1, -1, dt / p.eta_d, -dt * p.eta_c], 0.0, 0.0)   # soc
            add([ig[k], ia[k]], [1, -p.pg_max], -np.inf, 0.0)                                        # g <= Pg a
            add([ig[k], ia[k]], [1, -p.pg_min], 0.0, np.inf)                                         # g >= Pg_min a
            if k == 0: add([iy[0], iu[0]], [1, -1], -u_prev, np.inf)                                 # y_k >= u_k - u_{k-1}
            else: add([iy[k], iu[k], iu[k - 1]], [1, -1, 1], 0.0, np.inf)
            add([ia[k], iu[k]], [1, -1], -np.inf, 0.0)                                               # a_k <= u_k
            cs = [ia[k], iu[k]]; vs = [1.0, -1.0]; known = 0.0
            for sidx in range(k - d + 1, k + 1):
                if sidx >= 0:
                    add([ia[k], iy[sidx]], [1, 1], -np.inf, 1.0)                                     # a_k + y_s <= 1
                    cs.append(iy[sidx]); vs.append(1.0)
                elif s_hist is not None and sidx == s_hist:
                    add([ia[k]], [1], 0.0, 0.0); known += 1.0                                        # start in history: not yet available
            add(cs, vs, -known, np.inf)                                                              # a_k >= u_k - sum y
        add([isoc[0]], [1], soc, soc)
        A = sps.csr_matrix((vals, (rows, cols)), shape=(r, nv))
        lb = np.zeros(nv); ubv = np.full(nv, np.inf)
        lb[isoc] = p.soc_min; ubv[isoc] = p.soc_max
        ubv[ig] = p.pg_max; ubv[ipd] = p.p_inv_kw; ubv[ipc] = p.p_inv_kw
        ubv[iu] = 1.0; ubv[ia] = 1.0; ubv[iy] = 1.0
        lb[nv - 1] = 1.0; ubv[nv - 1] = 1.0      # constant objective offset (see PLAN.md I3); 0 = literal PROTOCOL objective
        integrality = np.zeros(nv); integrality[iu] = 0 if self.relax else 1
        return dict(c=c, A=A, lo=np.array(lo), hi=np.array(hi), lb=lb, ub=ubv, integ=integrality,
                    idx=dict(ig=ig, ipd=ipd, ipc=ipc, iun=iun, isd=isd, iu=iu, ia=ia, iy=iy, isoc=isoc), nv=nv)

    def solve(self, p, soc, gen_on, rem, ub_full):
        N = self.N
        ub = ub_full[:N]
        m = self.build(p, soc, gen_on, rem, ub)
        tail = ub_full[N:p.horizon]
        R_off, _ = reserve_required(p, tail, p.d_steps, H=len(tail)); R_on, _ = reserve_required(p, tail, 0, H=len(tail))
        idx = m["idx"]
        # add terminal row
        extra = sps.csr_matrix(([1.0, (R_off - R_on)], ([0, 0], [idx["isoc"][N], idx["ia"][N - 1]])), shape=(1, m["nv"]))
        A = sps.vstack([m["A"], extra]).tocsr()
        lo = np.concatenate([m["lo"], [R_off]]); hi = np.concatenate([m["hi"], [np.inf]])
        t0 = time.perf_counter()
        res = milp(m["c"], constraints=LinearConstraint(A, lo, hi), integrality=m["integ"], bounds=Bounds(m["lb"], m["ub"]),
                   options=dict(time_limit=self.time_limit, mip_rel_gap=self.gap, presolve=True))
        dt_s = time.perf_counter() - t0
        return res, m, dt_s, (R_off, R_on)

    def act(self, env):
        p = env.p; t = env.t
        ub_full = env.scn.ub[t:t + p.horizon]
        self.stats["steps"] += 1
        res, m, dt_s, Rs = self.solve(p, env.soc, env.gen_on, env.rem, ub_full)
        self.stats["solves"] += 1; self.stats["solve_time_s"] += dt_s
        gap = getattr(res, "mip_gap", None)
        self.stats["limit_hits"] += int(res.status == 1)
        if res.x is None:                                   # DP1(a): fallback only when no incumbent exists
            self.stats["no_incumbent"] += 1
            prop = FALLBACK_ACTION; self.last_plan = None
        else:
            self.stats["gaps"].append(float(gap) if gap is not None and np.isfinite(gap) else float("nan"))
            db = getattr(res, "mip_dual_bound", None)                    # W2: absolute gap in objective units (L)
            self.stats["abs_gaps"].append(float(res.fun - db) if db is not None and np.isfinite(db) and res.fun is not None else float("nan"))
            x = res.x; idx = m["idx"]
            u0 = x[idx["iu"][0]] > 0.5
            g0 = x[idx["ig"][0]]
            prop = (1.0 if u0 else 0.0, float(np.clip(g0 / p.pg_max, 0, 1)), 1.0)
            self.last_plan = dict(x=x, idx=idx, R=Rs, status=res.status, fun=res.fun)
        a, lvl, info = shield_action(p, env.soc, env.gen_on, env.rem, env.scn.ub[t:], prop, H=p.horizon)
        self.last_level = lvl; self.last_info = info
        self.stats["interventions"] += int(lvl > 0 and prop is not FALLBACK_ACTION)
        self.stats["c_blocked"] += int(bool(info.get("c_blocked")))
        return a
