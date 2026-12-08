"""Synthetic PV, load and forecast error. ALL SYNTHETIC. Deterministic given (params, seed, n_days, error_mode).
PV = pvlib Ineichen clear-sky GHI at the stated coordinate x Markov clear-sky index x pv_kwp x PR (GHI used as plane-of-array proxy).
Forecast: nhat_k = net_k + e_k, one forecast value per target step (fixed vintage), |e_k| <= eps_kw by construction."""
from dataclasses import dataclass
from functools import lru_cache
import numpy as np
from .params import MinigridParams, HELDOUT_SEED_MIN

_P = np.array([[0.917, 0.070, 0.013],      # clear -> clear, partial, overcast (5-min transitions; assumed)
               [0.080, 0.833, 0.087],
               [0.040, 0.070, 0.890]])
_P = _P / _P.sum(1, keepdims=True)
_K_MEAN = np.array([0.98, 0.55, 0.20])
_K_SD = np.array([0.03, 0.15, 0.06])


@lru_cache(maxsize=400)
def _clearsky_ghi(lat, lon, alt, tz, doy, n):
    import pandas as pd
    from pvlib.location import Location
    loc = Location(lat, lon, tz=tz, altitude=alt)
    t0 = pd.Timestamp("2027-01-01", tz=tz) + pd.Timedelta(days=int(doy) - 1)
    times = pd.date_range(t0, periods=n, freq="5min")
    return loc.get_clearsky(times, model="ineichen")["ghi"].to_numpy(dtype=float)


@dataclass
class Scenario:
    pv: np.ndarray        # kW, true
    load: np.ndarray      # kW, true
    net: np.ndarray       # kW, true load - pv
    err: np.ndarray       # kW, forecast error e (nhat = net + e)
    nhat: np.ndarray      # kW, forecast of net load
    ub: np.ndarray        # nhat + eps (worst-case net load known to controller/shield)
    eps_kw: float
    n_steps: int          # episode length; arrays are longer by the horizon
    seed: int


def _load_shape(h):
    g = lambda mu, s: np.exp(-0.5 * ((h - mu) / s) ** 2)
    return 0.30 + 0.20 * g(7.0, 1.3) + 0.15 * g(12.5, 2.5) + 0.65 * g(19.5, 1.7)


def make_scenario(p: MinigridParams, seed: int, n_days: int = 1, error_mode: str = "ar1", eps_kw=None, err_bound_kw=None) -> Scenario:
    """eps_kw: bound the shield/controller uses (ub = nhat + eps_kw). err_bound_kw: bound the TRUE forecast errors respect
    (default = eps_kw; larger only for the labelled stress cell, PROTOCOL 5.5)."""
    if seed >= HELDOUT_SEED_MIN:
        raise ValueError("seed >= HELDOUT_SEED_MIN is reserved for heldout/ (closed until G2)")
    rng = np.random.default_rng(seed)
    spd = p.steps_per_day
    tot_days = n_days + int(np.ceil(p.horizon / spd)) + 0     # extra day(s) so windows never run off the end
    n = tot_days * spd
    doy0 = int(rng.integers(1, 366 - tot_days))
    ghi = np.concatenate([_clearsky_ghi(p.lat, p.lon, p.altitude_m, p.tz, doy0 + i, spd) for i in range(tot_days)])
    # Markov clear-sky index with AR(1) within-state noise
    s = int(rng.integers(0, 3)); u = rng.random(n); z = rng.standard_normal(n)
    k = np.empty(n); nz = 0.0; cum = np.cumsum(_P, axis=1)
    for i in range(n):
        s = int(np.searchsorted(cum[s], u[i]))
        s = min(s, 2)
        nz = 0.7 * nz + np.sqrt(1 - 0.49) * z[i]
        k[i] = _K_MEAN[s] + _K_SD[s] * nz
    k = np.clip(k, 0.05, 1.10)
    pv = np.clip(p.pv_kwp * p.pv_pr * ghi / 1000.0 * k, 0.0, p.pv_kwp)
    # load
    h = (np.arange(n) % spd) * p.dt_h
    shape = _load_shape(h); shape = shape / _load_shape(np.linspace(0, 24, 2000)).max()
    day_scale = np.repeat(np.exp(0.05 * rng.standard_normal(tot_days)), spd)
    nz2 = np.zeros(n); w = rng.standard_normal(n)
    for i in range(1, n):
        nz2[i] = 0.9 * nz2[i - 1] + np.sqrt(1 - 0.81) * w[i]
    load = np.clip(p.load_peak_kw * shape * day_scale * (1 + 0.05 * nz2), 0.05 * p.load_peak_kw, None)
    net = load - pv
    eps = p.eps_kw if eps_kw is None else eps_kw
    eb = eps if err_bound_kw is None else err_bound_kw
    if error_mode == "ar1":
        e = np.zeros(n); w3 = rng.standard_normal(n)
        for i in range(1, n):
            e[i] = 0.95 * e[i - 1] + np.sqrt(1 - 0.9025) * 0.5 * eb * w3[i]
        e = np.clip(e, -eb, eb)
    elif error_mode == "uniform":
        e = rng.uniform(-eb, eb, n)
    elif error_mode == "bang":
        e = eb * rng.choice([-1.0, 1.0], n)
    elif error_mode == "worst":          # truth = nhat + eb everywhere (nhat = net - eb): adversary for the reserve
        e = -eb * np.ones(n)
    elif error_mode == "none":
        e = np.zeros(n)
    else:
        raise ValueError(error_mode)
    nhat = net + e
    return Scenario(pv=pv, load=load, net=net, err=e, nhat=nhat, ub=nhat + eps, eps_kw=eps, n_steps=n_days * spd, seed=seed)
