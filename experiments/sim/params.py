"""Parameters. Every value is ASSUMED (typical small-minigrid magnitudes), none is sourced or calibrated to a real site.
Units: kW, kWh, litres, hours. Sensitivity ranges are listed in MODEL_CARD.md."""
from dataclasses import dataclass, replace

HELDOUT_SEED_MIN = 1_000_000   # seeds >= this are reserved for heldout/ (closed until G2); make_scenario refuses them.


@dataclass(frozen=True)
class MinigridParams:
    dt_h: float = 1.0 / 12.0            # 5-minute step
    steps_per_day: int = 288
    # site (stated tropical coordinate: Kumasi, Ghana; used only for the clear-sky curve)
    lat: float = 6.69
    lon: float = -1.62
    altitude_m: float = 250.0
    tz: str = "Africa/Accra"
    # PV
    pv_kwp: float = 200.0
    pv_pr: float = 0.80                 # performance ratio, GHI-to-AC, assumed
    # load
    load_peak_kw: float = 100.0         # nominal evening peak of the synthetic village load = nominal peak net load (PV is 0 at night)
    # battery
    batt_kwh: float = 400.0
    soc_min_frac: float = 0.20
    soc_max_frac: float = 1.00
    eta_c: float = 0.95
    eta_d: float = 0.95
    p_inv_kw: float = 120.0             # inverter limit, both directions (AC side)
    # generator
    kappa: float = 1.2                  # generator capacity / nominal peak net load
    gen_min_frac: float = 0.30          # minimum load as fraction of capacity
    d_steps: int = 3                    # start-up delay in 5-min steps (command at t -> available at t + d)
    fuel_a: float = 0.25                # L/kWh slope
    fuel_b_frac: float = 0.08           # L/h no-load per kW rated (fuel = a*P + b*on)
    # forecast
    eps_frac: float = 0.10              # per-step net-load forecast error bound, as fraction of load_peak_kw
    horizon: int = 288                  # forecast / reserve window H (steps)
    # reward (development only)
    voll_l_per_kwh: float = 5.0         # fuel-equivalent penalty per kWh unserved
    terminal_value_l_per_kwh: float = 0.30

    # derived
    @property
    def soc_min(self): return self.soc_min_frac * self.batt_kwh
    @property
    def soc_max(self): return self.soc_max_frac * self.batt_kwh
    @property
    def pg_max(self): return self.kappa * self.load_peak_kw
    @property
    def pg_min(self): return self.gen_min_frac * self.pg_max
    @property
    def fuel_b(self): return self.fuel_b_frac * self.pg_max     # L/h
    @property
    def eps_kw(self): return self.eps_frac * self.load_peak_kw
    @property
    def step_energy_kwh(self): return self.p_inv_kw * self.dt_h / self.eta_d   # one step's maximum battery draw

    def but(self, **kw):
        return replace(self, **kw)
