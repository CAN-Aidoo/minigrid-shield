"""Run PROTOCOL section 6 checks; merges results into results/validation.json. DEV seeds only.
python3 experiments/validate.py [--only V1,V15,...] [--v19de DIR]   (V20 needs the torch venv)"""
import json, os, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
from experiments import validation_checks as V, provenance

OUT = os.path.join(ROOT, "results", "validation.json")
FAST = [("V1", V.v1), ("V2", V.v2), ("V3", V.v3), ("V4", V.v4), ("V5-7", V.v5_v7), ("V8-10", V.v8_v10), ("V11", V.v11), ("V12", V.v12), ("V13-14", V.v13_v14),
        ("V15", V.v15), ("V16", V.v16), ("V18", V.v18), ("V19a-c", V.v19a_b_c), ("V21", V.v21), ("V22", V.v22), ("V23", V.v23), ("V26", V.v26), ("V25", V.v25), ("V17", V.v17),
        ("V20", V.v20), ("V24", V.v24)]


def merge(results):
    cur = json.load(open(OUT)) if os.path.exists(OUT) else dict(checks={})
    for r in results: cur["checks"][r["id"]] = r
    cur["label"] = "VALIDATION (development seeds only; instrument checks, not scored results)"
    cur["manifest"] = provenance.manifest(extra=dict(note="validation run"))
    cur["summary"] = {s: sum(1 for c in cur["checks"].values() if c["status"] == s) for s in ("PASS", "FAIL", "NOT_RUN")}
    os.makedirs(os.path.dirname(OUT), exist_ok=True); json.dump(cur, open(OUT, "w"), indent=1, default=str)


if __name__ == "__main__":
    only = None; quick = "--quick" in sys.argv                    # --quick: V1-V23 and V26, no timing (V24) and no V25; use with --out PATH
    if "--out" in sys.argv: OUT = os.path.abspath(sys.argv[sys.argv.index("--out") + 1])
    if "--only" in sys.argv: only = sys.argv[sys.argv.index("--only") + 1].split(",")
    if "--v19de" in sys.argv:
        d = sys.argv[sys.argv.index("--v19de") + 1]; ks = [float(x) for x in sys.argv[sys.argv.index("--kappas") + 1].split(",")] if "--kappas" in sys.argv else None
        os.makedirs(d, exist_ok=True); per = V.v19de(kappas=ks, out_dir=d); print(json.dumps(per, indent=1)); sys.exit(0)
    if "--collect-v19de" in sys.argv:
        d = sys.argv[sys.argv.index("--collect-v19de") + 1]; per = {}
        for k in V.design.KAPPA_LEVELS: per[str(k)] = json.load(open(os.path.join(d, f"v19de_kappa{k}.json")))
        merge(V.v19d_e_result(per)); sys.exit(0)
    nfail = 0
    for name, fn in FAST:
        if quick and name in ("V24", "V25"): continue
        if only and not any(name.startswith(o) or o in name for o in only): continue
        t0 = time.time(); r = fn(); r = r if isinstance(r, list) else [r]; merge(r)
        for x in r: print(f"{x['id']:5s} {x['status']:8s} ({time.time() - t0:6.1f}s) {x['name']}", flush=True)
        nfail += sum(x['status'] == 'FAIL' for x in r)
    if quick: sys.exit(1 if nfail else 0)
