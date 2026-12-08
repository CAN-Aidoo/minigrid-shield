"""Gymnasium-style environment (reset/step/observation_space/action_space). If gymnasium is installed the class subclasses
gymnasium.Env; otherwise it is a plain class with the same API. Action: Box(-1,1,(3,)) -> (cmd_on = a0>0, g_frac=(a1+1)/2,
bcap=(a2+1)/2). Reward (development only): -(fuel_l + voll*unserved_kwh) per step + terminal value of stored energy."""
import numpy as np
from .scenario import make_scenario
from .plant import plant_step
from .reserve import shield_action, ff_bound
import json, os

_CAL = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'analysis', 'design_calibration.json')


def history_bounds():
    """N_max, r_max (kW, kW/step) from analysis/design_calibration.json (calibration days 300-399)."""
    h = json.load(open(_CAL))['history_bounds']
    return h['N_max_kw'], h['r_max_kw_per_step']


def ff_n_last(scn, t):
    """Last measured net load n_{t-1} for the forecast-free bound; at t = 0 nothing has been measured, so use N_max (most conservative,
    no look at the current step's truth; interpretation I6 in PLAN.md)."""
    return scn.net[t - 1] if t > 0 else history_bounds()[0]


def shield_for(p, kind, env_like, action, H=None):
    """One entry point for every shield: kind 'rstar' (R*, C) or 'ff' (forecast-free bound, fast backward-recursion form)."""
    t = env_like.t
    if kind == 'rstar':
        return shield_action(p, env_like.soc, env_like.gen_on, env_like.rem, env_like.scn.ub[t:], action, H=H)
    if kind == 'ff':
        nm, rm = history_bounds()
        n_last = ff_n_last(env_like.scn, t)
        return shield_action(p, env_like.soc, env_like.gen_on, env_like.rem, ff_bound(n_last, (p.horizon if H is None else H) + 1, nm, rm), action, H=H)
    raise ValueError(kind)


try:
    import gymnasium as gym
    _Base = gym.Env
    _HAVE_GYM = True
except Exception:       # pragma: no cover
    gym = None; _Base = object; _HAVE_GYM = False

OBS_DIM = 11


class MinigridEnv(_Base):
    metadata = {"render_modes": []}

    def __init__(self, params, seeds=None, n_days=1, shield=False, shield_H=None, error_mode="ar1", init_soc_range=(0.4, 1.0), shield_kind="rstar", err_bound_kw=None):
        self.p = params; self.n_days = n_days; self.use_shield = bool(shield); self.shield_H = shield_H
        self.shield_kind = shield_kind; self.err_bound_kw = err_bound_kw
        self.error_mode = error_mode; self.init_soc_range = init_soc_range
        self.seeds = list(seeds) if seeds is not None else [0]
        self._scen_cache = {}
        self._rng = np.random.default_rng(0)
        if _HAVE_GYM:
            self.observation_space = gym.spaces.Box(-5.0, 5.0, (OBS_DIM,), np.float32)
            self.action_space = gym.spaces.Box(-1.0, 1.0, (3,), np.float32)
        self.t = 0

    # ---- scenario access
    def _scenario(self, seed):
        key = (seed, self.n_days, self.error_mode, self.err_bound_kw)
        if key not in self._scen_cache:
            self._scen_cache[key] = make_scenario(self.p, seed, self.n_days, self.error_mode, err_bound_kw=self.err_bound_kw)
        return self._scen_cache[key]

    def reset(self, seed=None, options=None, scenario_seed=None, soc0=None):
        if seed is not None:
            self._rng = np.random.default_rng(seed)
        ss = scenario_seed if scenario_seed is not None else self.seeds[int(self._rng.integers(len(self.seeds)))]
        self.scn = self._scenario(ss)
        self.t = 0
        f = soc0 if soc0 is not None else self._rng.uniform(*self.init_soc_range) * self.p.batt_kwh
        self.soc = float(min(max(f, self.p.soc_min), self.p.soc_max)); self.soc_init = self.soc
        self.gen_on = False; self.rem = 0
        self.tot = dict(fuel=0.0, unserved=0.0, dump=0.0, starts=0, interventions=0, steps=0, c_blocked=0, cannot_certify=0)
        return self._obs(), {"scenario_seed": ss}

    # ---- views for controllers
    def nhat_window(self, n=None):
        n = self.p.horizon if n is None else n
        return self.scn.nhat[self.t:self.t + n]

    def ub_window(self, n=None):
        n = self.p.horizon if n is None else n
        return self.scn.ub[self.t:self.t + n]

    def _obs(self):
        p = self.p; t = self.t; sp = p.steps_per_day; pk = p.load_peak_kw
        nh = self.scn.nhat
        w = lambda a, b: nh[t + a:t + b]
        ang = 2 * np.pi * (t % sp) / sp
        o = np.array([(self.soc - p.soc_min) / (p.soc_max - p.soc_min), float(self.gen_on),
                      self.rem / max(p.d_steps, 1), np.sin(ang), np.cos(ang), nh[t] / pk,
                      w(0, 12).mean() / pk, w(0, 36).mean() / pk, w(0, 72).mean() / pk, w(0, 36).max() / pk,
                      w(0, 36).min() / pk], dtype=np.float32)
        return o

    @staticmethod
    def decode(a):
        return (1.0 if a[0] > 0 else 0.0, float(np.clip((a[1] + 1) / 2, 0, 1)), float(np.clip((a[2] + 1) / 2, 0, 1)))

    def step(self, action, decoded=False):
        p = self.p; t = self.t
        act = tuple(action) if decoded else self.decode(np.asarray(action, dtype=float))
        lvl = 0
        if self.use_shield:
            act, lvl, sinfo = shield_for(p, self.shield_kind, self, act, H=self.shield_H)
            self.tot['c_blocked'] += int(bool(sinfo.get('c_blocked'))); self.tot['cannot_certify'] += int(bool(sinfo.get('fallback_cannot_certify')))
        on, gf, bc = act
        o = plant_step(p, self.soc, self.gen_on, self.rem, on > 0.5, gf, bc, self.scn.pv[t], self.scn.load[t])
        self.soc, self.gen_on, self.rem = o["soc"], o["gen_on"], o["rem"]
        self.t += 1
        tt = self.tot
        tt["fuel"] += o["fuel"]; tt["unserved"] += o["unserved"] * p.dt_h; tt["dump"] += o["dump"] * p.dt_h
        tt["starts"] += o["started"]; tt["interventions"] += int(lvl > 0); tt["steps"] += 1
        r = -(o["fuel"] + p.voll_l_per_kwh * o["unserved"] * p.dt_h)
        terminated = False; truncated = self.t >= self.scn.n_steps
        if truncated:
            r += p.terminal_value_l_per_kwh * (self.soc - self.soc_init)
        info = dict(plant=o, level=lvl, balance_residual=self._resid(o, self.scn.pv[t], self.scn.load[t]))
        return (self._obs() if not truncated else self._obs_last()), r, terminated, truncated, info

    def _obs_last(self):
        return self._obs()

    @staticmethod
    def _resid(o, pv, load):
        return pv + o["g"] + o["p_dis"] - (load - o["unserved"] + o["p_chg"] + o["dump"])
