"""Instrument checks (development, pre-G1). DEV seeds only (< 1_000_000, here 0..99). These are not scored results."""
import numpy as np
import pytest
from experiments.sim import (MinigridParams, make_scenario, plant_step, reserve_required, reserve_prefix, shield_action,
                             FALLBACK_ACTION, MinigridEnv, LoadFollowing, FallbackController, RandomController,
                             ShieldedController, simulate, HELDOUT_SEED_MIN)

TOL = 1e-9


def rand_params(rng):
    return MinigridParams(kappa=float(rng.choice([0.6, 0.9, 1.2, 1.6])), d_steps=int(rng.choice([0, 1, 3, 6])),
                          eps_frac=float(rng.choice([0.0, 0.05, 0.1, 0.2])), eta_c=float(rng.uniform(0.85, 1)),
                          eta_d=float(rng.uniform(0.85, 1)), p_inv_kw=float(rng.uniform(60, 160)),
                          batt_kwh=float(rng.uniform(150, 600)), horizon=int(rng.choice([36, 144, 288])))


# 1. energy balance every step
@pytest.mark.parametrize("seed", range(6))
def test_energy_balance_every_step(seed):
    rng = np.random.default_rng(seed); p = rand_params(rng)
    s = make_scenario(p, seed)
    soc = float(rng.uniform(p.soc_min, p.soc_max)); gen_on = False; rem = 0; soc0 = soc; ledger = 0.0
    for t in range(p.steps_per_day):
        a = (float(rng.random() < 0.4), float(rng.random()), float(rng.random()))
        o = plant_step(p, soc, gen_on, rem, a[0] > .5, a[1], a[2], s.pv[t], s.load[t])
        resid = s.pv[t] + o["g"] + o["p_dis"] - (s.load[t] - o["unserved"] + o["p_chg"] + o["dump"])
        assert abs(resid) < TOL
        ledger += (o["p_chg"] * p.eta_c - o["p_dis"] / p.eta_d) * p.dt_h
        assert p.soc_min - TOL <= o["soc"] <= p.soc_max + TOL
        assert o["p_dis"] <= p.p_inv_kw + TOL and o["p_chg"] <= p.p_inv_kw + TOL
        assert o["unserved"] >= -TOL and o["dump"] >= -TOL
        soc, gen_on, rem = o["soc"], o["gen_on"], o["rem"]
    assert abs((soc - soc0) - ledger) < 1e-7        # battery ledger closes over the day


def test_generator_start_delay_timing():
    p = MinigridParams(d_steps=3, kappa=1.0)
    soc, gen_on, rem = 300.0, False, 0
    outs = []
    for t in range(6):
        o = plant_step(p, soc, gen_on, rem, True, 1.0, 1.0, 0.0, 50.0)
        outs.append(o["g"]); soc, gen_on, rem = o["soc"], o["gen_on"], o["rem"]
    assert outs == [0.0, 0.0, 0.0, p.pg_max, p.pg_max, p.pg_max]       # command at t=0 -> available at t=d


def test_determinism_bit_identical():
    p = MinigridParams()
    a = simulate(p, ShieldedController(RandomController(3)), 7, traces=True)
    b = simulate(p, ShieldedController(RandomController(3)), 7, traces=True)
    assert all(np.array_equal(a["traces"][k], b["traces"][k]) for k in a["traces"])
    assert a["fuel_l"] == b["fuel_l"] and a["unserved_kwh"] == b["unserved_kwh"]


def test_heldout_seeds_refused():
    with pytest.raises(ValueError):
        make_scenario(MinigridParams(), HELDOUT_SEED_MIN)


# 2. analytic constant net load, hand calculation
def test_analytic_constant_net_no_generator():
    p = MinigridParams(kappa=0.0, d_steps=0, eps_frac=0.1, eta_d=0.9, eta_c=0.9, p_inv_kw=500.0, batt_kwh=1000.0)
    n0, eps, H = 40.0, 10.0, 24
    ub = np.full(H + 5, n0 + eps)
    hand = p.soc_min + (n0 + eps) * H * (1 / 12) / 0.9              # = 200 + 50*24/12/0.9
    assert abs(hand - (200 + 50 * 2 / 0.9)) < 1e-9
    R, inf = reserve_required(p, ub, rem=p.d_steps, H=H)
    assert not inf and abs(R - hand) < 1e-9 and abs(reserve_prefix(p, ub, p.d_steps, H) - hand) < 1e-9


def test_analytic_constant_net_with_generator_after_delay():
    p = MinigridParams(kappa=1.5, d_steps=4, eta_d=0.9, eta_c=0.9, p_inv_kw=500.0, batt_kwh=1000.0)   # Pg=150
    n0, eps, H = 60.0, 10.0, 50
    ub = np.full(H + 5, n0 + eps)
    hand = p.soc_min + (n0 + eps) * 4 * (1 / 12) / 0.9               # peak of the cumulative deficit is at j = d
    for fn in (reserve_required, reserve_prefix):
        R = fn(p, ub, 4, H=H); R = R[0] if isinstance(R, tuple) else R
        assert abs(R - hand) < 1e-9
    # rem smaller (generator already starting) lowers the reserve
    assert reserve_required(p, ub, 2, H=H)[0] < hand
    assert abs(reserve_required(p, ub, 0, H=H)[0] - p.soc_min) < 1e-9     # generator online and big enough: floor only


def test_inverter_limit_enters():
    p = MinigridParams(kappa=0.0, eta_d=1.0, p_inv_kw=30.0, batt_kwh=1000.0)
    ub = np.full(20, 50.0)
    R, _ = reserve_required(p, ub, 0, H=12)
    assert abs(R - (p.soc_min + 30.0 * 12 / 12)) < 1e-9               # draw is limited to 30 kW; 20 kW is unavoidable shortfall


# 3. Hussain, Bui, Kim 2018 Eq. (13) special case: kappa=0, eps=0, d=n=H, unit efficiency, no power limit, deficit >= 0
@pytest.mark.parametrize("seed", range(20))
def test_hussain_eq13_special_case(seed):
    rng = np.random.default_rng(seed)
    n = int(rng.integers(3, 40))
    p = MinigridParams(kappa=0.0, d_steps=n, eps_frac=0.0, eta_c=1.0, eta_d=1.0, p_inv_kw=1e9, batt_kwh=1e6)
    nl = rng.uniform(0.0, 100.0, n + 3)                               # NL >= 0 as in Eq. (12)
    hussain = p.soc_min + p.dt_h * nl[:n].sum()                       # Eq. (13) in energy units over an H-term window (Eq. 13 as printed sums t..t+n, i.e. n+1 terms; set H to the term count)
    R, _ = reserve_required(p, nl, rem=n, H=n)
    assert abs(R - hussain) < 1e-6 * max(1.0, hussain) and abs(reserve_prefix(p, nl, n, H=n) - hussain) < 1e-6 * max(1.0, hussain)


def test_rstar_not_above_hussain_when_net_load_changes_sign():
    rng = np.random.default_rng(5)
    p = MinigridParams(kappa=0.0, d_steps=30, eps_frac=0.0, eta_c=1.0, eta_d=1.0, p_inv_kw=1e9, batt_kwh=1e6)
    nl = rng.uniform(-60.0, 100.0, 40)
    hussain = p.soc_min + p.dt_h * np.maximum(nl[:30], 0).sum()
    assert reserve_required(p, nl, 30, H=30)[0] <= hussain + 1e-9


def test_prefix_equals_recursion_when_ceiling_slack():
    rng = np.random.default_rng(1)
    for _ in range(200):
        p = rand_params(rng).but(batt_kwh=1e6)
        s = make_scenario(p, int(rng.integers(0, 50)))
        t = int(rng.integers(0, 288)); rem = int(rng.integers(0, p.d_steps + 1))
        assert abs(reserve_required(p, s.ub[t:], rem)[0] - reserve_prefix(p, s.ub[t:], rem)) < 1e-6


# 4. random sweep: fallback from any state with soc >= R* never has an avoidable shortfall when errors stay inside eps
def run_fallback(p, soc, gen_on, rem, net_true, H):
    unserved_excess = 0.0
    for k in range(H):
        o = plant_step(p, soc, gen_on, rem, True, 1.0, 1.0, max(-net_true[k], 0.0), max(net_true[k], 0.0))
        g_avail = p.pg_max if o["rem_before"] == 0 else 0.0
        unav = max(0.0, net_true[k] - g_avail - p.p_inv_kw)
        unserved_excess += max(0.0, o["unserved"] - unav) * p.dt_h
        soc, gen_on, rem = o["soc"], o["gen_on"], o["rem"]
    return unserved_excess


def test_random_sweep_sufficiency():
    rng = np.random.default_rng(11); n_checked = 0
    for i in range(400):
        p = rand_params(rng); s = make_scenario(p, int(rng.integers(0, 60)), error_mode="uniform")
        t = int(rng.integers(0, 288)); H = p.horizon
        gen_on = bool(rng.random() < 0.5); rem = int(rng.integers(0, p.d_steps + 1)) if gen_on else 0
        eff_rem = rem if gen_on else p.d_steps
        R, infeas = reserve_required(p, s.ub[t:], eff_rem, H=H)
        if infeas: continue
        soc = float(rng.uniform(R, p.soc_max))
        err = rng.uniform(-p.eps_kw, p.eps_kw, H)                     # errors inside eps (relative to the forecast)
        net_true = s.nhat[t:t + H] + err
        assert run_fallback(p, soc, gen_on, rem, net_true, H) < 1e-7
        n_checked += 1
    assert n_checked > 150


# 5. adversarial: reserve lowered by more than one step's energy below R* can be broken by an error sequence inside eps
def test_adversarial_below_rstar_breaks():
    rng = np.random.default_rng(13); broken_big = 0; n_big = 0; broken_tiny = 0; n_tiny = 0; ok_at_R = 0; n_R = 0
    for i in range(300):
        p = rand_params(rng); s = make_scenario(p, int(rng.integers(0, 60)), error_mode="none")
        t = int(rng.integers(0, 288)); H = p.horizon; rem = p.d_steps
        R, infeas = reserve_required(p, s.ub[t:], rem, H=H)
        if infeas or R - p.soc_min < 1e-6: continue
        adv = s.ub[t:t + H]                                            # worst-case sequence: truth = nhat + eps everywhere
        n_R += 1; ok_at_R += run_fallback(p, R, False, 0, adv, H) < 1e-7
        for m, kind in ((1.05 * p.step_energy_kwh, "big"), (1e-3, "tiny")):
            soc = R - m
            if soc < p.soc_min: continue
            ex = run_fallback(p, soc, False, 0, adv, H)
            if kind == "big": n_big += 1; broken_big += ex > 1e-9
            else: n_tiny += 1; broken_tiny += ex > 1e-9
    assert n_R > 100 and ok_at_R == n_R                                # at R*: never breaks
    assert n_big > 50 and broken_big == n_big                          # lowered by > one step's energy: always broken
    print(f"tightness: at R* ok {ok_at_R}/{n_R}; lowered >1 step broken {broken_big}/{n_big}; lowered 1e-3 kWh broken {broken_tiny}/{n_tiny}")


# 6. end-to-end: shield + random policy, kappa >= 1.5 (feasible, tail-free regime), errors inside eps
@pytest.mark.parametrize("mode", ["ar1", "bang", "worst"])
def test_shield_end_to_end_random_policy(mode):
    p = MinigridParams(kappa=1.6, d_steps=3, eps_frac=0.10, horizon=288)
    bad = 0; inv_viol = 0
    for seed in range(6):
        env = MinigridEnv(p, seeds=[seed], error_mode=mode); env.reset(scenario_seed=seed, soc0=p.soc_max)
        ctl = ShieldedController(RandomController(seed)); ctl.reset(env); done = False
        while not done:
            ub = env.scn.ub[env.t:]
            rs = env.rem if env.gen_on else p.d_steps
            R, _ = reserve_required(p, ub, rs)
            if env.soc < R - 1e-7: inv_viol += 1
            a = ctl.act(env)
            _, _, _, done, info = env.step(a, decoded=True)
            o = info["plant"]; g_av = p.pg_max if (o["rem_before"] == 0 and o["gen_on"]) else (p.pg_max if (not o["gen_on"] and p.d_steps == 0) else 0.0)
            if inv_viol == 0 and o["unserved"] > 1e-9: bad += 1
    assert inv_viol == 0 and bad == 0


def test_negative_control_unshielded_random_policy_has_shortfalls():
    p = MinigridParams(kappa=1.6, d_steps=3, eps_frac=0.10)
    tot = sum(simulate(p, RandomController(s), s, soc0=p.soc_max)["unserved_kwh"] for s in range(3))
    assert tot > 1.0                      # the check above has power: the same policy without the shield does short-fall
    shielded = sum(simulate(p, ShieldedController(RandomController(s)), s, soc0=p.soc_max)["unserved_kwh"] for s in range(3))
    assert shielded == 0.0
