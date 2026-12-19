"""Tests for analysis/analyse.py and analysis/figures.py on SYNTHETIC fixtures only (analysis/tests/make_synthetic.py).
Never reads results/scored/ or any held-out path. Run: python3 -I -m pytest -q analysis/tests  (or python3 -I analysis/tests/test_analyse.py)"""
import csv, filecmp, glob, math, os, shutil, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ANA = os.path.dirname(HERE); ROOT = os.path.dirname(ANA)
sys.path.insert(0, ANA); sys.path.insert(0, HERE); sys.path.insert(0, ROOT)
import analyse as A
import make_synthetic as MS

os.environ.setdefault("SOURCE_DATE_EPOCH", "1765000000")
_TMP = tempfile.mkdtemp(prefix="ana_test_"); JOBS = os.path.join(_TMP, "jobs"); PLAN = os.path.join(_TMP, "plan.csv")
MS.main(JOBS, PLAN, ndays=40, mpc_days=5)


def run(out, *extra, jobs=JOBS, plan=PLAN):
    return A.main(["--stage", "p3", "--results", jobs, "--plan", plan, "--out", out, "--numbers", os.path.join(out, "numbers.tex"),
                   "--results-md", os.path.join(out, "RESULTS.md"), "--boot", "2000", "--boot-q5", "200", *extra])


def rows(path): return list(csv.DictReader(open(path)))


def test_jobname_matches_driver():
    from experiments.scored import jname as driver_jname
    for r in csv.DictReader(open(os.path.join(ROOT, "experiments", "plan_jobs.csv"))):
        assert A.jname(r) == driver_jname(r)


def test_planted_effects_and_decisions():
    out = os.path.join(_TMP, "o1"); assert run(out) == 0
    q3 = {(float(r["kappa"]), float(r["eps_kw"])): r for r in rows(os.path.join(out, "q3_p3.csv"))}
    planted = {0.0: -0.30, 13.0: -0.40, 53.0: 0.0, 92.0: 0.90}
    for e, v in planted.items(): assert abs(float(q3[(1.2, e)]["dG"]) - v) < 0.06, (e, q3[(1.2, e)]["dG"])
    assert [q3[(1.2, e)]["decision"] for e in (0.0, 13.0, 53.0, 92.0)] == ["supported", "supported", "within margin", "refuted"]
    assert all(q3[(1.2, e)]["rule"] == "ratio" for e in planted)
    assert q3[(1.0, 13.0)]["decision"] == "descriptive" and q3[(0.5, 0.0)]["decision"].startswith("exploratory")
    assert abs(float(q3[(1.0, 0.0)]["dG"]) - (0.4 * 25 - 65) / 25) < 0.1        # ff = fallback F at kappa <= 1.0
    cx = rows(os.path.join(out, "q1_counterexamples_p3.csv"))
    cls = rows(os.path.join(out, "mpc_class_p3.csv")); assert cls and all(not r["cls"].startswith("undefined") for r in cls)   # S > 0 in fixture
    assert len(cx) == 1 and cx[0]["controller"] == "random+Rstar_C" and cx[0]["mode"] == "worst" and float(cx[0]["kappa"]) == 1.0
    q2 = rows(os.path.join(out, "q2_p3.csv")); assert sum(int(r["survived"]) for r in q2) == 2
    q2s = A.q2(A.Stage("p3", JOBS, list(csv.DictReader(open(PLAN)))))
    assert not q2s["eps_invariant"] and q2s["testable"] == 24000                    # planted survivor at one eps only: no merge

    tex = open(os.path.join(out, "numbers.tex")).read()
    for m in ("\\QoneDecisionEval}{refuted}", "\\QtwoDecisionEval}{refuted}", "\\QthreeKHighERealDecisionEval}{refuted}",
              "\\QthreeOverall}{refuted at P3 (provisional; held-out confirmatory)}", "\\InputsCompleteEval}{complete}"):
        assert m in tex, m
    assert abs(float([l for l in tex.splitlines() if "QoneBoundDayEval" in l][0].split("}{")[1].split("}")[0]) - (1 - 0.05 ** (1 / 40))) < 1e-4
    lines = [l for l in tex.splitlines() if l.startswith("\\newcommand")]
    assert lines and all("% src=analysis/analyse.py" in l for l in lines)
    assert "np.float64" not in tex
    for m in ("PreregCommit}{", "TauA}{10^{-6}}", "StepMin}{5}", "BattKWh}{400}", "PinvKW}{120}", "DeltaFactor}{1.05}", "BonfLevel}{98.75}",
              "NSeeds}{8}", "NPolicies}{16}", "NDaysMPC}{5}", "NDaysQtwo}{20}", "MPCTimeLimitS}{1.0}", "PinvLowKW}{90}", "VfifteenDevDays}{20}"):
        assert "\\" + m in tex, m
    md = open(os.path.join(out, "RESULTS.md")).read(); assert "simulation only" in md


def test_decision_rules_unit():
    base = dict(insufficient=False, S_lo=1.0, dG=0.0, dG_lo=-0.1, dG_hi=0.05, dF=0.0, dF_lo=-1, dF_hi=1, m_L=2.5, t_lo=-1.0)
    assert A.q3_decide(dict(base))[1] == "within margin"
    assert A.q3_decide(dict(base, dG_lo=-0.5, dG_hi=-0.1))[1] == "supported"
    assert A.q3_decide(dict(base, dG=0.5, dG_lo=0.2, dG_hi=0.8, t_lo=0.5))[1] == "refuted"
    assert A.q3_decide(dict(base, dG=0.5, dG_lo=0.2, dG_hi=0.8, t_lo=-0.5))[1] == "inconclusive (t guard)"
    assert A.q3_decide(dict(base, dG=0.05, dG_lo=0.01, dG_hi=0.3))[1] == "inconclusive"
    lit = dict(base, S_lo=-1.0, dG=-5, dG_lo=-9, dG_hi=-1)                         # S not significant: ratio ignored
    assert A.q3_decide(lit) == ("litre", "within margin")
    assert A.q3_decide(dict(lit, dF=5, dF_lo=3, dF_hi=7, t_lo=2))[1] == "refuted"
    assert A.q3_decide(dict(base, insufficient=True))[1] == "insufficient"
    assert A.q3_overall({"p3": {1: "supported", 2: "supported"}, "p4b": {1: "supported", 2: "supported"}}) == "supported"
    assert A.q3_overall({"p3": {1: "supported"}, "p4b": {1: "refuted"}}) == "refuted"
    assert A.q3_overall({"p3": {1: "supported"}, "p4b": {1: "within margin"}}) == "mixed"


def test_bootstrap_shares_day_indices():
    import numpy as np
    M = np.arange(12.0).reshape(3, 4); reps = A.two_way_means([M, M], 50)
    assert (reps[:, 0] == reps[:, 1]).all()                          # same draws for every matrix (F11)
    assert A.ratio_reps(np.array([1.0]), np.array([0.0]))[0] == math.inf   # F2


def test_incomplete_and_insufficient():
    jobs2 = os.path.join(_TMP, "jobs_missing"); shutil.copytree(JOBS, jobs2)
    victims = [f for f in sorted(glob.glob(os.path.join(jobs2, "*_eval_P3_RL_k1.2_e0.0_d2_s1[123].json")))]
    assert len(victims) == 3
    for v in victims: os.remove(v)
    out = os.path.join(_TMP, "o2"); assert run(out, jobs=jobs2) == 2             # refuses by default
    assert not os.path.exists(os.path.join(out, "numbers.tex"))
    assert run(out, "--allow-incomplete", jobs=jobs2) == 0
    q3 = {(float(r["kappa"]), float(r["eps_kw"])): r for r in rows(os.path.join(out, "q3_p3.csv"))}
    assert q3[(1.2, 0.0)]["decision"] == "insufficient" and q3[(1.2, 0.0)]["n_units_d2"] == "5"   # 5 < 6 valid policies (F10)
    assert "\\InputsCompleteEval}{INCOMPLETE}" in open(os.path.join(out, "numbers.tex")).read()


def test_heldout_refused_while_g2_open():
    _orig = A.g2_approved; A.g2_approved = lambda *a, **k: False      # simulate G2 open (the real gate is approved since 2026-12-17)
    try:
        _check_refused()
    finally:
        A.g2_approved = _orig


def _check_refused():
    assert A.main(["--stage", "p4b", "--results", JOBS, "--heldout-results", JOBS, "--plan", PLAN, "--out", os.path.join(_TMP, "o3"),
                   "--numbers", os.path.join(_TMP, "o3", "n.tex"), "--results-md", os.path.join(_TMP, "o3", "R.md")]) == 3
    assert not os.path.exists(os.path.join(_TMP, "o3", "n.tex"))


def test_two_stage_path_when_g2_approved(monkeypatch=None):
    """Code path only: pretend G2 is approved and point P4b at a SYNTHETIC copy relabelled as eval_P4b rows."""
    held = os.path.join(_TMP, "held"); os.makedirs(held, exist_ok=True); plan2 = os.path.join(_TMP, "plan2.csv")
    rs = list(csv.DictReader(open(PLAN))); p3 = {(r["controller"], r["kappa"], r["eps_kw"], r["d"], r["seed"]): r for r in rs if r["phase"] == "eval_P3"}
    for r in rs:
        if r["phase"] == A.PHASE["p4b"]:
            src = p3[(r["controller"], r["kappa"], r["eps_kw"], r["d"], r["seed"])]; r["ndays"] = src["ndays"]
            for ext in (".json", ".done"): shutil.copy(os.path.join(JOBS, A.jname(src) + ext), os.path.join(held, A.jname(r) + ext))
    with open(plan2, "w", newline="") as fh: w = csv.DictWriter(fh, list(rs[0]), lineterminator="\n"); w.writeheader(); w.writerows(rs)
    orig = A.g2_approved; A.g2_approved = lambda: True
    try:
        out = os.path.join(_TMP, "o4")
        assert A.main(["--stage", "both", "--results", JOBS, "--heldout-results", held, "--plan", plan2, "--out", out,
                       "--numbers", os.path.join(out, "numbers.tex"), "--results-md", os.path.join(out, "RESULTS.md"), "--boot", "1000", "--boot-q5", "100"]) == 0
    finally:
        A.g2_approved = orig
    tex = open(os.path.join(out, "numbers.tex")).read()
    import figures as F
    F.main(["--out-csv", out, "--no-teaser"])
    assert {"fig_q3_p3.pdf", "fig_q3_p4b.pdf", "fig_q5_p4b.pdf"} <= set(os.listdir(os.path.join(out, "fig")))
    assert "\\QthreeKHighERealDecisionHeld}{refuted}" in tex and "\\QthreeOverall}{refuted}" in tex and "StagesAgreeQthree}{yes}" in tex


def test_deterministic_outputs_and_figures():
    o5, o6 = os.path.join(_TMP, "o5"), os.path.join(_TMP, "o6")
    assert run(o5) == 0 and run(o6) == 0
    for f in sorted(os.listdir(o5)):
        if os.path.isfile(os.path.join(o5, f)): assert filecmp.cmp(os.path.join(o5, f), os.path.join(o6, f), shallow=False), f
    import figures as F
    F.main(["--out-csv", o5, "--stage", "p3"]); F.main(["--out-csv", o6, "--stage", "p3"])
    figs = sorted(os.listdir(os.path.join(o5, "fig"))); assert figs == ["fig_q1_p3.pdf", "fig_q2_p3.pdf", "fig_q3_p3.pdf", "fig_q3g_p3.pdf", "fig_q5_p3.pdf", "fig_teaser.pdf"]
    fc = rows(os.path.join(o5, "fuel_curves_p3.csv")); assert {r["controller"] for r in fc} >= {"LF", "RL", "Rstar_posthoc", "ff_posthoc", "ff_equals_F", "MPC"}
    assert all(float(r["level"]) == A.LEVEL_FAMILY for r in fc if r["kappa"] == "1.2")
    for f in figs: assert filecmp.cmp(os.path.join(o5, "fig", f), os.path.join(o6, "fig", f), shallow=False), f


def test_q2_eps_invariant_states_counted_once():
    import hashlib, json
    jobs3 = os.path.join(_TMP, "jobs_q2"); shutil.copytree(JOBS, jobs3)
    for f in glob.glob(os.path.join(jobs3, "*Q2tightness_k1.0_e0.0_d2_s.json")):
        j = json.load(open(f)); j["broke_decision"] = j["testable"]; j["survived"] = []; json.dump(j, open(f, "w"))
        open(f[:-5] + ".done", "w").write(hashlib.sha256(open(f, "rb").read()).hexdigest())
    q = A.q2(A.Stage("p3", jobs3, list(csv.DictReader(open(PLAN)))))
    assert q["eps_invariant"] and q["n_distinct_cells"] == 6 and q["testable"] == 6000 and q["testable_all_cells"] == 24000 and q["decision"] == "supported"


if __name__ == "__main__":
    fails = 0
    for n, f in sorted(globals().items()):
        if n.startswith("test_") and callable(f):
            try: f(); print("PASS", n)
            except Exception as e: fails += 1; print("FAIL", n, repr(e)[:300])
    shutil.rmtree(_TMP, ignore_errors=True); sys.exit(1 if fails else 0)
