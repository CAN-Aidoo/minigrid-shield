"""simulate(params, controller, seed) -> dict. Deterministic given seed (scenario + initial SoC derive from seed)."""
import time
import numpy as np
from .env import MinigridEnv


def simulate(params, controller, seed, n_days=1, error_mode="ar1", soc0=None, traces=False):
    env = MinigridEnv(params, seeds=[seed], n_days=n_days, error_mode=error_mode)
    env.reset(seed=seed, scenario_seed=seed, soc0=soc0 if soc0 is not None else 0.8 * params.batt_kwh)
    controller.reset(env)
    tr = {k: [] for k in ("soc", "g", "unserved", "resid", "level")} if traces else None
    max_resid = 0.0; interv = 0; t_ctl = 0.0; done = False; ret = 0.0
    while not done:
        t0 = time.perf_counter()
        a = controller.act(env)
        t_ctl += time.perf_counter() - t0
        _, r, _, done, info = env.step(a, decoded=True)
        ret += r
        max_resid = max(max_resid, abs(info["balance_residual"]))
        interv += int(getattr(controller, "last_level", 0) > 0)
        if traces:
            tr["soc"].append(env.soc); tr["g"].append(info["plant"]["g"]); tr["unserved"].append(info["plant"]["unserved"])
            tr["resid"].append(info["balance_residual"]); tr["level"].append(info["level"])
    out = dict(controller=getattr(controller, "name", "?"), seed=seed, fuel_l=env.tot["fuel"], unserved_kwh=env.tot["unserved"],
               dump_kwh=env.tot["dump"], gen_starts=env.tot["starts"], interventions=interv, steps=env.tot["steps"],
               max_balance_residual_kw=max_resid, controller_time_s=t_ctl, ret=ret, soc_end=env.soc)
    if traces: out["traces"] = {k: np.array(v) for k, v in tr.items()}
    return out
