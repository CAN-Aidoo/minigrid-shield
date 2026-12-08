"""One 5-minute plant step. Single AC bus: pv + g + p_dis = load - unserved + p_chg + dump (exact, every step).
The battery inverter is the balancing unit. Controller actions: generator on/off command, generator power fraction,
battery discharge allowance fraction (bcap; below 1 it rations the battery and can create unserved energy)."""


def plant_step(p, soc, gen_on, rem, cmd_on, g_frac, bcap, pv, load):
    """Returns dict. State in: soc (kWh), gen_on (bool: commanded on, running or starting), rem (steps until available).
    Generator: command on at t with d_steps -> available from step t+d. Command off stops it at once (no cool-down; documented)."""
    dt = p.dt_h
    if cmd_on:
        if not gen_on:
            gen_on, rem = True, p.d_steps
            started = 1
        else:
            started = 0
    else:
        gen_on, rem, started = False, 0, 0
    if gen_on and rem == 0:
        g = g_frac * p.pg_max
        if g < p.pg_min: g = p.pg_min
        if g > p.pg_max: g = p.pg_max
    else:
        g = 0.0
    fuel = (p.fuel_a * g + p.fuel_b) * dt if gen_on else 0.0
    net = load - pv - g
    p_dis = p_chg = unserved = dump = 0.0
    if net > 0.0:
        cap = bcap * p.p_inv_kw
        avail = (soc - p.soc_min) * p.eta_d / dt
        if avail < cap: cap = avail
        if cap < 0.0: cap = 0.0
        p_dis = net if net < cap else cap
        unserved = net - p_dis
        soc_new = soc - p_dis / p.eta_d * dt
    else:
        surplus = -net
        cap = p.p_inv_kw
        room = (p.soc_max - soc) / (p.eta_c * dt)
        if room < cap: cap = room
        if cap < 0.0: cap = 0.0
        p_chg = surplus if surplus < cap else cap
        dump = surplus - p_chg
        soc_new = soc + p_chg * p.eta_c * dt
    if gen_on and rem > 0:
        rem_new = rem - 1
    else:
        rem_new = rem
    return dict(soc=soc_new, gen_on=gen_on, rem=rem_new, g=g, p_dis=p_dis, p_chg=p_chg, unserved=unserved,
                dump=dump, fuel=fuel, started=started, rem_before=rem)
