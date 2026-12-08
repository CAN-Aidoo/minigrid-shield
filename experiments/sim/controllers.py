"""Controllers: act(env) -> (cmd_on, g_frac, bcap). Controllers read only env.soc, gen state, forecast windows (never true values)."""
import numpy as np
from .reserve import shield_action, FALLBACK_ACTION


class FallbackController:
    name = "fallback"
    def reset(self, env): pass
    def act(self, env): return FALLBACK_ACTION


class RandomController:
    name = "random"
    def __init__(self, seed=0, p_on=0.3): self.rng = np.random.default_rng(seed); self.p_on = p_on
    def reset(self, env): pass
    def act(self, env):
        return (float(self.rng.random() < self.p_on), float(self.rng.random()), float(self.rng.random()))


class LoadFollowing:
    """HOMER-style load-following dispatcher (documented adaptation, not HOMER's code): the generator runs only when the
    battery cannot carry the net load, produces just the net load (no battery charging from the generator), battery
    discharges first. Start-up lead: switch on when the usable battery energy falls below `lead` steps of current net load
    plus an energy margin. Minimum run `min_run` steps. All thresholds are assumptions."""
    name = "load_following"
    def __init__(self, margin_frac=0.10, min_run=6): self.margin_frac = margin_frac; self.min_run = min_run
    def reset(self, env): self.run = 0
    def act(self, env):
        p = env.p; n = float(env.scn.nhat[env.t])
        usable = max(env.soc - p.soc_min, 0.0)
        need = (p.d_steps + 1) * p.dt_h * max(n, 0.0) / p.eta_d + self.margin_frac * p.batt_kwh
        want_on = (usable < need and n > 0) or (n > p.p_inv_kw)
        if env.gen_on:
            self.run += 1
            if self.run < self.min_run: want_on = True
            elif n <= 0 and not want_on: want_on = False
            elif usable >= need * 1.5: want_on = False
            else: want_on = True
        else:
            self.run = 0
        g_frac = min(max(n, 0.0) / p.pg_max, 1.0)
        return (1.0 if want_on else 0.0, g_frac, 1.0)


class ShieldedController:
    """Wraps any controller with the R* shield (used by simulate; the env flag env.use_shield does the same)."""
    def __init__(self, inner, H=None): self.inner = inner; self.H = H; self.name = inner.name + "+Rstar"; self.last_level = 0
    def reset(self, env): self.inner.reset(env)
    def act(self, env):
        a = self.inner.act(env)
        a2, lvl, self.last_info = shield_action(env.p, env.soc, env.gen_on, env.rem, env.scn.ub[env.t:], a, H=self.H)
        self.last_level = lvl
        return a2


class GenOff:
    """Inner policy that never starts the generator (stress for the shield)."""
    name = "genoff"
    def reset(self, env): pass
    def act(self, env): return (0.0, 0.0, 1.0)


class KindShielded:
    """Wrap an inner controller with the shield of `kind` ('rstar' = (R*, C), 'ff' = forecast-free) using shield_for."""
    def __init__(self, inner, kind="rstar", H=None):
        self.inner = inner; self.kind = kind; self.H = H; self.name = inner.name + "+" + kind; self.last_level = 0; self.last_info = {}
    def reset(self, env): self.inner.reset(env)
    def act(self, env):
        from .env import shield_for
        a = self.inner.act(env)
        a2, lvl, info = shield_for(env.p, self.kind, env, a, H=self.H)
        self.last_level = lvl; self.last_info = info
        return a2
