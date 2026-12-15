"""Paper figures (IEEE two-column widths; PDF; deterministic). Reads only analysis/out/*.csv written by analyse.py, except the
teaser, which simulates ONE synthetic development day (spare DEV seed 250; never an evaluation or held-out day) to illustrate
SoC, R*, the forecast-free reserve and generator output. Every caption-relevant label says "synthetic" / "simulation".

Usage: python3 -I analysis/figures.py [--out-csv analysis/out] [--fig-dir analysis/out/fig] [--stage p3]"""
import argparse, csv, math, os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, ROOT)
plt.rcParams.update({"font.size": 8, "font.family": "serif", "axes.linewidth": 0.6, "lines.linewidth": 1.0,
                     "pdf.fonttype": 42, "savefig.bbox": "tight", "svg.hashsalt": "canlabs"})
COL = 3.5                                     # IEEE column width (in)
C = {"Rstar_posthoc": "#1f5fa8", "ff": "#b5462e", "ff_equals_F": "#b5462e", "inloop_Rstar": "#4b9b62", "mpc": "#7a5aa6", "grey": "#777777"}
META = {"CreationDate": None, "Producer": None, "Creator": "analysis/figures.py"}


def rd(path):
    if not os.path.exists(path) or os.path.getsize(path) == 0: return []
    out = []
    for r in csv.DictReader(open(path)):
        for k, v in r.items():
            try: r[k] = float(v)
            except (TypeError, ValueError): pass
        out.append(r)
    return out


def save(fig, d, name):
    os.makedirs(d, exist_ok=True); p = os.path.join(d, name)
    fig.savefig(p, metadata=META); plt.close(fig); return p


def teaser(d):
    from experiments import design
    from experiments.sim import LoadFollowing, KindShielded, MinigridEnv
    from experiments.sim.reserve import reserve_required, ff_bound
    from experiments.sim.env import ff_n_last
    k, e, dd, seed = 1.2, 53.0, 6, 250                             # spare DEV day (development namespace)
    p = design.cell_params(k, e, dd); env = MinigridEnv(p, seeds=[seed], n_days=1, error_mode="ar1")
    env.reset(seed=seed, scenario_seed=seed, soc0=0.8 * p.batt_kwh); c = KindShielded(LoadFollowing(), "rstar"); c.reset(env)
    soc, R, Rff, g = [], [], [], []; done = False
    while not done:
        t = env.t
        R.append(reserve_required(p, env.scn.ub[t:], p.d_steps, H=p.horizon)[0])
        Rff.append(reserve_required(p, ff_bound(ff_n_last(env.scn, t), p.horizon + 1, design.N_MAX_KW, design.R_MAX_KW), p.d_steps, H=p.horizon)[0])
        a = c.act(env); _, _, _, done, info = env.step(a, decoded=True); soc.append(env.soc); g.append(info["plant"]["g"])
    h = np.arange(len(soc)) * p.dt_h
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(COL, 2.6), sharex=True, gridspec_kw=dict(height_ratios=[2, 1]))
    a1.plot(h, soc, color="k", label="SoC (LF + (R*, C) shield)"); a1.plot(h, R, color=C["Rstar_posthoc"], ls="--", label="R* (forecast, ε = 53 kW)")
    a1.plot(h, Rff, color=C["ff"], ls=":", label="forecast-free reserve"); a1.axhline(p.soc_min, color=C["grey"], lw=0.5)
    a1.set_ylabel("energy (kWh)"); a1.legend(fontsize=6, frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2)
    fig.text(0.99, 0.005, "synthetic development day; simulation only", fontsize=5, ha="right", color=C["grey"])
    a2.plot(h, g, color="#444444"); a2.set_ylabel("generator (kW)"); a2.set_xlabel("hour of day")
    return save(fig, d, "fig_teaser.pdf")


def _cell_label(r): return f"{r['kappa']:.1f}/{r['eps_kw']:.0f}/{int(r['d'])}"


def fig_q1(rows, d, stage):
    if not rows: return None
    agg = {}
    for r in rows:
        key = (r["kappa"], r["eps_kw"], r["d"]); a = agg.setdefault(key, [0, 0]); a[0] += r["certified"]; a[1] += r["A_gt_tau"]
    keys = sorted(agg, key=lambda x: (-x[0], x[1], x[2])); x = np.arange(len(keys))
    fig, ax = plt.subplots(figsize=(COL * 2, 1.8))
    ax.bar(x, [agg[k][0] for k in keys], color=C["Rstar_posthoc"], width=0.7, label="certified episodes")
    fails = [agg[k][1] for k in keys]
    for xi, f, k in zip(x, fails, keys):
        if f: ax.text(xi, agg[k][0] * 1.02, f"×{int(f)}", color="red", ha="center", va="bottom", fontsize=6, zorder=5)
    ax.set_xticks(x); ax.set_xticklabels([f"{k[0]:.1f}/{k[1]:.0f}/{int(k[2])}" for k in keys], rotation=90, fontsize=5)
    ax.set_ylabel("certified episodes"); ax.set_xlabel("cell κ / ε (kW) / d")
    ax.set_title(f"Q1 soundness ({stage}): red marks = certified episodes with A > 1e-6 kWh; synthetic simulation", fontsize=7)
    return save(fig, d, f"fig_q1_{stage}.pdf")


def fig_q2(rows, d, stage):
    if not rows: return None
    rows = sorted(rows, key=lambda r: (-r["kappa"], r["eps_kw"], r["d"])); x = np.arange(len(rows))
    fig, ax = plt.subplots(figsize=(COL * 2, 1.8))
    ax.bar(x, [r["testable"] for r in rows], color="#cfd8e3", width=0.7, label="testable states")
    ax.bar(x, [r["survived"] for r in rows], color="red", width=0.7, label="did not break at R* − 1.05 E_step")
    ax.set_xticks(x); ax.set_xticklabels([_cell_label(r) for r in rows], rotation=90, fontsize=5); ax.set_ylabel("states")
    ax.legend(fontsize=6, frameon=False); ax.set_title(f"Q2 tightness ({stage}); synthetic simulation", fontsize=7)
    return save(fig, d, f"fig_q2_{stage}.pdf")


def fig_q3(g, mpc, d, stage):
    if not g: return None
    fig, axs = plt.subplots(1, 3, figsize=(COL * 2, 2.0), sharey=False)
    for ax, k in zip(axs, (1.2, 1.0, 0.5)):
        for sh in ("Rstar_posthoc", "ff", "ff_equals_F", "inloop_Rstar"):
            r = sorted([x for x in g if x["kappa"] == k and x["shield"] == sh], key=lambda x: x["eps_kw"])
            if not r: continue
            e = [x["eps_kw"] for x in r]; y = np.array([x["G"] for x in r], float)
            lo = np.array([x["lo"] for x in r], float); hi = np.array([x["hi"] for x in r], float)
            yerr = np.vstack([np.clip(y - lo, 0, None), np.clip(hi - y, 0, None)]); yerr[~np.isfinite(yerr)] = 0
            lab = {"Rstar_posthoc": "(R*, C) post hoc", "ff": "forecast-free", "ff_equals_F": "forecast-free (= fallback F)", "inloop_Rstar": "(R*, C) in loop"}[sh]
            ax.errorbar(e, y, yerr=yerr, color=C[sh], marker="o", ms=2.5, capsize=1.5, lw=0.8, label=lab, ls="--" if sh == "inloop_Rstar" else "-")
        m = sorted([x for x in mpc if x["kappa"] == k], key=lambda x: x["eps_kw"])
        if m: ax.plot([x["eps_kw"] for x in m], [x["G_MPC"] for x in m], "s", color=C["mpc"], ms=2.5, label="MPC (exploratory, 20 days)")
        ax.axhline(0, color=C["grey"], lw=0.4); ax.axhline(0.5, color=C["grey"], lw=0.4, ls=":")
        ax.set_title(f"κ = {k}" + (" (exploratory)" if k == 0.5 else (" (descriptive)" if k == 1.0 else " (family)")), fontsize=7)
        ax.set_xlabel("ε (kW)"); ax.set_xticks([0, 13, 53, 92])
    axs[0].set_ylabel("give-back G (95% CI)"); axs[0].legend(fontsize=5, frameon=False)
    fig.suptitle(f"Q3 fuel give-back versus forecast-error bound ({stage}); synthetic simulation", fontsize=7, y=1.07)
    return save(fig, d, f"fig_q3_{stage}.pdf")


def fig_q5(rows, d, stage):
    rows = [r for r in rows if str(r["contrast"]).startswith("b")]
    if not rows: return None
    rows = sorted(rows, key=lambda r: (r["eps_kw"], r["d"])); x = np.arange(len(rows))
    fig, ax = plt.subplots(figsize=(COL, 1.8))
    yp = np.array([r["sd_policy"] for r in rows]); yd = np.array([r["sd_day"] for r in rows])
    ax.errorbar(x - 0.1, yp, yerr=[yp - [r["sd_policy_lo"] for r in rows], np.array([r["sd_policy_hi"] for r in rows]) - yp], fmt="o", ms=2.5, color=C["Rstar_posthoc"], capsize=1.5, label="between-policy SD")
    ax.errorbar(x + 0.1, yd, yerr=[yd - [r["sd_day_lo"] for r in rows], np.array([r["sd_day_hi"] for r in rows]) - yd], fmt="s", ms=2.5, color=C["grey"], capsize=1.5, label="day SD")
    ax.set_xticks(x); ax.set_xticklabels([f"{r['eps_kw']:.0f}/{int(r['d'])}" for r in rows], fontsize=6); ax.set_xlabel("ε (kW) / d, κ = 1.2")
    ax.set_ylabel("SD of F_R*C − F_ff (L/day)"); ax.legend(fontsize=6, frameon=False)
    ax.set_title(f"Q5 policy-to-policy variation (descriptive, {stage}); synthetic simulation", fontsize=7)
    return save(fig, d, f"fig_q5_{stage}.pdf")


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--out-csv", default=os.path.join(HERE, "out")); ap.add_argument("--fig-dir", default=None)
    ap.add_argument("--stage", default="p3"); ap.add_argument("--no-teaser", action="store_true")
    a = ap.parse_args(argv); fd = a.fig_dir or os.path.join(a.out_csv, "fig"); o = lambda n: os.path.join(a.out_csv, f"{n}_{a.stage}.csv")
    made = [] if a.no_teaser else [teaser(fd)]
    made += [fig_q1(rd(o("q1")), fd, a.stage), fig_q2(rd(o("q2")), fd, a.stage), fig_q3(rd(o("g_curves")), rd(o("mpc_class")), fd, a.stage), fig_q5(rd(o("q5")), fd, a.stage)]
    print("figures:", [os.path.relpath(m, ROOT) for m in made if m]); return 0


if __name__ == "__main__":
    sys.exit(main())
