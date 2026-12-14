"""Job primitives shared by run.py (pilot) and scored.py (scored driver): atomic outputs with a done-marker, resumable, plus
the per-day evaluation loop. A job is DONE only if both <name>.json and <name>.done exist and the marker's SHA-256 matches the json;
anything else is re-run from scratch (a half-written job after a container replacement is never trusted)."""
import hashlib, json, os, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
from experiments import provenance
from experiments.sim import FallbackController, make_scenario
from experiments.sim.metrics import run_episode, certified_episode, TAU_A


def _sha(path): return hashlib.sha256(open(path, "rb").read()).hexdigest()


def is_done(outdir, name):
    j, m = os.path.join(outdir, name + ".json"), os.path.join(outdir, name + ".done")
    return os.path.exists(j) and os.path.exists(m) and open(m).read().strip() == _sha(j)


def save_job(outdir, name, obj, label="PILOT - development data only, not a result", seed=None, cell=None):
    os.makedirs(outdir, exist_ok=True)
    obj = dict(label=label, job=name, **obj); obj["manifest"] = provenance.manifest(seed=seed, cell=cell)
    j = os.path.join(outdir, name + ".json"); tmp = j + ".tmp"
    json.dump(obj, open(tmp, "w"), indent=1, default=float); os.replace(tmp, j)
    open(os.path.join(outdir, name + ".done"), "w").write(_sha(j))        # marker written last
    return j


def _load_ckpt(ckpt):
    """Rows already finished in an earlier (killed) session: one JSON row per line; a torn last line is ignored."""
    done = {}
    if ckpt and os.path.exists(ckpt):
        for line in open(ckpt):
            try: row = json.loads(line)
            except Exception: continue
            done[(row["mode"], row["day"])] = row
    return done


def evaluate_rows(p, make, day_modes, err_bound_kw=None, ckpt=None):
    """day_modes: list of (mode, [days]). Returns per-episode rows (A against fallback from the same initial state).
    ckpt: optional per-day checkpoint file (JSON lines). Each day is an independent, deterministic episode with a fresh controller
    (make() per day), so resuming from the checkpoint gives exactly the rows an uninterrupted run gives."""
    rows = []; prev = _load_ckpt(ckpt); fh = None
    if ckpt:
        os.makedirs(os.path.dirname(ckpt), exist_ok=True)
        torn = os.path.exists(ckpt) and os.path.getsize(ckpt) > 0 and not open(ckpt, "rb").read().endswith(b"\n")
        fh = open(ckpt, "a")
        if torn: fh.write("\n")                                                  # isolate a torn last line from new rows
    for mode, days in day_modes:
        for s in days:
            if (mode, s) in prev: rows.append(prev[(mode, s)]); continue
            scn = make_scenario(p, s, error_mode=mode, err_bound_kw=err_bound_kw); cert, _ = certified_episode(p, scn, 0.8 * p.batt_kwh, eps_check=err_bound_kw is None)
            c = make(); r = run_episode(p, c, s, mode, err_bound_kw=err_bound_kw); uf = run_episode(p, FallbackController(), s, mode, err_bound_kw=err_bound_kw)["unserved_kwh"]
            row = dict(day=s, mode=mode, certified=bool(cert), A=max(0.0, r["unserved_kwh"] - uf), U=r["unserved_kwh"], U_F=uf, fuel=r["fuel_l"], fuel_adj=r["fuel_adj_l"],
                       starts=r["starts"], interventions=r["interventions"], c_blocked=r["c_blocked"], cannot_certify=r["cannot_certify"], ctl_s=r["controller_time_s"])
            if hasattr(c, "stats"):
                row["mpc"] = {k: v for k, v in c.stats.items() if k not in ("gaps", "abs_gaps")}; row["mpc_gaps"] = c.stats["gaps"]; row["mpc_abs_gaps_L"] = c.stats["abs_gaps"]
            rows.append(row)
            if fh: fh.write(json.dumps(row, default=float) + "\n"); fh.flush(); os.fsync(fh.fileno())
    if fh: fh.close()
    return rows
