"""Pre-registered analysis: PROTOCOL.md sections 5.1-5.7 and every dated Deviation (DP1(a)+DP2 with W1-W3, DP3, DP3 sizing).

Reads only job files (<name>.json with a matching <name>.done SHA-256 marker) named by experiments/plan_jobs.csv; writes
analysis/out/*.csv, analysis/RESULTS.md and paper/numbers.tex (through labnum, every macro with a '% src=' provenance comment).
Figures: analysis/figures.py (reads analysis/out/*.csv only).

Stages: P3 (evaluation, results/scored/, plan phase eval_P3) always; P4b (held-out, plan phase eval_P4b_LOCKED_until_G2) only if
G2 is approved in .lab/gates.json; otherwise the P4b path refuses to run. Nothing is excluded because of its outcome.

Usage:  python3 -I analysis/analyse.py [--stage p3|p4b|both] [--results DIR] [--heldout-results DIR] [--out DIR]
                                       [--numbers PATH] [--results-md PATH] [--boot N] [--allow-incomplete]
Defaults: --stage both (P4b only when G2 is approved and its directory exists), --boot 10000 (PROTOCOL 5.3).
Exit 2 if inputs are incomplete (missing jobs or day counts that differ from the plan) unless --allow-incomplete, in which case
every output is labelled INCOMPLETE."""
import argparse, csv, json, math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.path.insert(0, ROOT)
from labnum import Numbers

_BOOT = [10000]                        # bootstrap replicates of the current run (set in main)
TAU_A = 1e-6                          # kWh, PROTOCOL section 2 (= experiments.sim.metrics.TAU_A)
BOOT_SEED = 20261208                  # PROTOCOL 3 / 5.3
LEVEL_FAMILY = 1 - 0.05 / 4           # 98.75%, DP3 sizing / G1 D3
LEVEL_95 = 0.95
MARGIN = 0.10                         # clause-3 margin m (D2)
STEPS_PER_DAY = 288
FAMILY = [(1.2, e) for e in (0.0, 13.0, 53.0, 92.0)]                 # clause-3 confirmatory family (D3)
K10_DESCRIPTIVE = [(1.0, e) for e in (0.0, 13.0, 53.0)]               # descriptive, outside the family (G1)
Q4_CELLS = [(0.5, e) for e in (0.0, 13.0, 53.0, 92.0)] + [(1.0, 92.0)]  # exploratory (5.4)
GAP_MED_MAX, GAP_P90_MAX = 0.05, 0.10                                 # W1
MPC_NAME = "robust MPC (exploratory, time-limited MILP)"
PHASE = {"p3": "eval_P3", "p4b": "eval_P4b_LOCKED_until_G2"}
STAGE_TAG = {"p3": "Eval", "p4b": "Held"}

KTAG = {1.2: "KHigh", 1.0: "KOne", 0.5: "KHalf"}
ETAG = {0.0: "EZero", 13.0: "ELow", 53.0: "EMid", 92.0: "EReal"}
DTAG = {2: "DTwo", 6: "DSix"}


# ------------------------------------------------------------------------------------------------ loading
def jname(r):
    """Job name exactly as experiments/scored.py names it (kept in sync by test_analyse.py)."""
    c = r["controller"].replace(" ", "").replace("+", "p").replace("(", "").replace(")", "").replace(",", "").replace("*", "S")
    return "{:04d}_{}_{}_k{}_e{}_d{}_s{}".format(int(r["order"]), r["phase"], c, r["kappa"], r["eps_kw"], r["d"], r["seed"])


def _sha(path):
    import hashlib
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def is_done(d, name):
    j, m = os.path.join(d, name + ".json"), os.path.join(d, name + ".done")
    return os.path.exists(j) and os.path.exists(m) and open(m).read().strip() == _sha(j)


def g2_approved():
    try:
        return json.load(open(os.path.join(ROOT, ".lab", "gates.json")))["G2"]["status"] == "approved"
    except Exception:
        return False


class Stage:
    """All jobs of one stage, indexed by (kappa, eps, d)."""
    def __init__(self, stage, rdir, plan_rows):
        self.stage, self.rdir = stage, rdir
        self.rows = [r for r in plan_rows if r["phase"] == PHASE[stage]]
        self.missing, self.daycount_issues = [], []
        self.cells = {}                     # (k, e, d) -> dict(controller -> {seed or None: job})
        self.stress, self.timing = [], None
        for r in self.rows:
            ctl = r["controller"]
            if ctl == "timing benchmark":
                if is_done(rdir, "timing_benchmark"): self.timing = json.load(open(os.path.join(rdir, "timing_benchmark.json")))
                else: self.missing.append("timing_benchmark")
                continue
            name = jname(r)
            if not is_done(rdir, name): self.missing.append(name); continue
            job = json.load(open(os.path.join(rdir, name + ".json")))
            if ctl.startswith("stress"): self.stress.append((ctl, job)); continue
            key = (float(r["kappa"]), float(r["eps_kw"]), int(float(r["d"])))
            seed = int(r["seed"]) if str(r["seed"]).isdigit() else None
            self.cells.setdefault(key, {}).setdefault(ctl, {})[seed] = job
            if "episodes" in job and r.get("ndays"):
                n_ar1 = len({x["day"] for x in job["episodes"] if x["mode"] == "ar1"})
                if n_ar1 != int(r["ndays"]): self.daycount_issues.append(f"{name}: {n_ar1} ar1 days, plan {r['ndays']}")

    @property
    def complete(self): return not self.missing and not self.daycount_issues

    def get(self, key, ctl): return self.cells.get(key, {}).get(ctl, {})


def ar1_by_day(job, field="fuel_adj"):
    return {x["day"]: x[field] for x in job["episodes"] if x["mode"] == "ar1"}


# ------------------------------------------------------------------------------------------------ statistics
def weights(rng, n, B):
    return rng.multinomial(n, np.full(n, 1.0 / n), size=B).astype(float)


def two_way_means(Ms, B, seed=BOOT_SEED, chunk=1000):
    """Two-way bootstrap (PROTOCOL 5.3, F11): per replicate, unit (policy) indices and day indices are drawn independently with
    replacement and the SAME draws are applied to every matrix in Ms (all n x N, same units and days). Returns B x len(Ms)."""
    n, N = Ms[0].shape; rng = np.random.default_rng(seed); out = np.empty((B, len(Ms)))
    for b0 in range(0, B, chunk):
        b = min(chunk, B - b0); wi = weights(rng, n, b); wj = weights(rng, N, b)
        for k, M in enumerate(Ms):
            out[b0:b0 + b, k] = ((wi @ M) * wj).sum(1) / (n * N)
    return out


def ratio_reps(num, den):
    return np.where(den > 0, num / np.where(den > 0, den, 1.0), np.inf)     # non-positive denominator -> +inf (F2)


def pct(x, level):
    a = (1 - level) / 2
    finite = np.where(np.isinf(x), 1e300, x)
    lo, hi = np.quantile(finite, [a, 1 - a])
    return (math.inf if lo >= 1e300 else float(lo)), (math.inf if hi >= 1e300 else float(hi))


def t_interval(v, level):
    from scipy.stats import t
    v = np.asarray(v, float); n = len(v)
    if n < 2: return (float("nan"), float("nan"))
    h = t.ppf(1 - (1 - level) / 2, n - 1) * v.std(ddof=1) / math.sqrt(n)
    return float(v.mean() - h), float(v.mean() + h)


def anova_two_way(X):
    """Method-of-moments two-way random effects, one observation per cell (Q5, DP3 sizing). Returns (var_policy, var_day, var_resid)."""
    n, N = X.shape; g = X.mean(); r = X.mean(1); c = X.mean(0)
    ms_r = N * ((r - g) ** 2).sum() / max(n - 1, 1); ms_c = n * ((c - g) ** 2).sum() / max(N - 1, 1)
    res = X - r[:, None] - c[None, :] + g; ms_e = (res ** 2).sum() / max((n - 1) * (N - 1), 1)
    return max(0.0, (ms_r - ms_e) / N), max(0.0, (ms_c - ms_e) / n), ms_e


def zero_fail_bound(n): return 1 - 0.05 ** (1.0 / n) if n > 0 else float("nan")


def cp_upper(k, n, level=0.95):
    from scipy.stats import beta
    if n == 0: return float("nan")
    return 1.0 if k >= n else float(beta.ppf(level, k + 1, n - k))


# ------------------------------------------------------------------------------------------------ matrices
def unit_matrices(st, k, e, shield_ctl, extra_seed_filter=None):
    """Units i = (d, seed) pooled over d (16 for 8 seeds x 2 d). Returns dict with matrices (n x N) over the common ar1 days:
    RL, SH (shielded), LF, FF (forecast-free post hoc at kappa 1.2; the fallback F elsewhere, PROTOCOL 3.5), and unit labels."""
    units, rows = [], {"RL": [], "SH": [], "LF": [], "FF": []}; days = None; per_d = {}
    for d in (2, 6):
        key = (k, e, d); rl = st.get(key, "RL"); sh = st.get(key, shield_ctl); lf = st.get(key, "LF").get(None)
        ffj = st.get(key, "RL+ff posthoc"); fj = st.get(key, "F").get(None)
        if lf is None: continue
        seeds = sorted(s for s in rl if s in sh and (s in ffj or (not ffj and fj is not None)))
        if extra_seed_filter: seeds = [s for s in seeds if extra_seed_filter(s)]
        per_d[d] = len(seeds)
        for s in seeds:
            ff = ffj[s] if ffj else fj
            maps = dict(RL=ar1_by_day(rl[s]), SH=ar1_by_day(sh[s]), LF=ar1_by_day(lf), FF=ar1_by_day(ff))
            dd = set.intersection(*[set(m) for m in maps.values()])
            days = dd if days is None else days & dd
            units.append((d, s)); [rows[kk].append(maps[kk]) for kk in rows]
    if not units: return None
    days = sorted(days)
    M = {kk: np.array([[m[j] for j in days] for m in v]) for kk, v in rows.items()}
    return dict(units=units, days=days, per_d=per_d, ff_is_fallback=not bool(st.get((k, e, 2), "RL+ff posthoc")), **M)


def q3_cell(st, k, e, level, B):
    """Q3 estimators for one (kappa, eps): ratio of means DeltaG, saving S, litre contrast DeltaF, G_R*, G_ff, paired t guard, MDD."""
    U = unit_matrices(st, k, e, "RL+Rstar_C posthoc")
    if U is None: return None
    C = U["SH"] - U["FF"]; Dn = U["LF"] - U["RL"]; GRn = U["SH"] - U["RL"]; GFn = U["FF"] - U["RL"]
    reps = two_way_means([C, Dn, GRn, GFn], B)
    dG = ratio_reps(reps[:, 0], reps[:, 1]); gR = ratio_reps(reps[:, 2], reps[:, 1]); gF = ratio_reps(reps[:, 3], reps[:, 1])
    est = lambda M: float(M.mean())
    S = est(Dn); dF = est(C)
    out = dict(kappa=k, eps_kw=e, n_units=len(U["units"]), n_units_d2=U["per_d"].get(2, 0), n_units_d6=U["per_d"].get(6, 0),
               n_days=len(U["days"]), level=level, ff_is_fallback=U["ff_is_fallback"],
               dG=dF / S if S > 0 else float("nan"), S=S, dF=dF,                    # ratio undefined when S <= 0 (F2)
               G_Rstar=est(GRn) / S if S > 0 else float("nan"), G_ff=est(GFn) / S if S > 0 else float("nan"),
               LF_mean=est(U["LF"]), m_L=0.01 * est(U["LF"]))
    out["dG_lo"], out["dG_hi"] = pct(dG, level); out["S_lo"], out["S_hi"] = pct(reps[:, 1], level)
    out["dF_lo"], out["dF_hi"] = pct(reps[:, 0], level)
    out["G_Rstar_lo"], out["G_Rstar_hi"] = pct(gR, LEVEL_95); out["G_ff_lo"], out["G_ff_hi"] = pct(gF, LEVEL_95)
    per_unit = C.mean(1); out["t_lo"], out["t_hi"] = t_interval(per_unit, level)
    vp, vd, ve = anova_two_way(C); n, N = C.shape
    se = math.sqrt(vp / n + vd / N + ve / (n * N))
    from scipy.stats import norm
    out["MDD_L"] = (norm.ppf(1 - (1 - level) / 2) + norm.ppf(0.80)) * se       # minimum detectable litre difference, power 0.80
    out["se_L"] = se
    out["insufficient"] = min(out["n_units_d2"], out["n_units_d6"]) < 6           # 5.6 / F10
    return out


def q3_decide(c):
    """PROTOCOL 5.3 + F2 saving switch + DP3-sizing t guard. Returns (rule, decision)."""
    if c is None: return "", "missing"
    if c["insufficient"]: return "", "insufficient"
    if c["S_lo"] > 0:
        rule, lo, hi, pt, m = "ratio", c["dG_lo"], c["dG_hi"], c["dG"], MARGIN
    else:
        rule, lo, hi, pt, m = "litre", c["dF_lo"], c["dF_hi"], c["dF"], c["m_L"]
    if hi < 0: return rule, "supported"
    if lo > 0 and pt > m:
        return rule, ("refuted" if c["t_lo"] > 0 else "inconclusive (t guard)")
    if hi < m: return rule, "within margin"
    return rule, "inconclusive"


def q3_overall(decs_by_stage):
    """F6 / DP3: supported if all four family cells are supported at both stages; refuted if clause 3 fires at any family cell
    (held-out confirmatory; evaluation reported at G2); otherwise mixed. With only P3 available the reading is provisional."""
    stages = list(decs_by_stage)
    if not any(decs_by_stage[s_] for s_ in stages): return "no family cell analysed"
    if any(d == "refuted" for d in decs_by_stage.get("p4b", {}).values()): return "refuted"
    if "p4b" not in stages:
        if any(d == "refuted" for d in decs_by_stage["p3"].values()): return "refuted at P3 (provisional; held-out confirmatory)"
        if all(d == "supported" for d in decs_by_stage["p3"].values()): return "supported at P3 (provisional)"
        return "mixed at P3 (provisional)"
    if all(d == "supported" for s in stages for d in decs_by_stage[s].values()): return "supported"
    return "mixed"


# ------------------------------------------------------------------------------------------------ Q1, Q2, stress, Q4, Q5, secondary
Q1_CTLS = ("RL+Rstar_C posthoc", "RL inloop Rstar_C", "random+Rstar_C")       # MPC: exploratory (DP3), reported apart


def q1(st):
    per, cx, cert_days, nc = [], [], set(), []; maxA_cert = 0.0
    mpc = dict(cert=0, fail=0)
    for key in sorted(st.cells):
        for ctl in Q1_CTLS + (MPC_NAME,):
            for seed, job in sorted(st.get(key, ctl).items(), key=lambda x: (x[0] is None, x[0] or 0)):
                eps_ = job["episodes"]; cert = [x for x in eps_ if x["certified"]]; fail = [x for x in cert if x["A"] > TAU_A]
                non = [x for x in eps_ if not x["certified"]]
                if ctl == MPC_NAME: mpc["cert"] += len(cert); mpc["fail"] += len(fail); continue
                per.append(dict(kappa=key[0], eps_kw=key[1], d=key[2], controller=ctl, seed=seed, episodes=len(eps_),
                                certified=len(cert), A_gt_tau=len(fail), noncert=len(non),
                                noncert_A_gt_tau=sum(1 for x in non if x["A"] > TAU_A),
                                noncert_U_mean=float(np.mean([x["U"] for x in non])) if non else float("nan")))
                cert_days |= {x["day"] for x in cert}; maxA_cert = max([maxA_cert] + [x["A"] for x in cert])
                cx += [dict(kappa=key[0], eps_kw=key[1], d=key[2], controller=ctl, seed=seed, day=x["day"], mode=x["mode"], A=x["A"])
                       for x in fail]
    cd = set()
    for key in st.cells:
        for ctl in Q1_CTLS:
            for job in st.get(key, ctl).values():
                cd |= {key + (x["day"],) for x in job["episodes"] if x["certified"]}
    n_ep = sum(r["certified"] for r in per); n_fail = sum(r["A_gt_tau"] for r in per)
    return dict(per=per, counterexamples=cx, n_certified=n_ep, n_fail=n_fail, n_days=len(cert_days), days=cert_days,
                n_cell_days=len(cd), bound_day=zero_fail_bound(len(cert_days)), bound_episode=zero_fail_bound(n_ep),
                bound_cell_day=zero_fail_bound(len(cd)), decision="supported" if n_fail == 0 else "refuted",
                mpc_certified=mpc["cert"], mpc_fail=mpc["fail"], max_A_certified=maxA_cert)


def q2(st):
    per = []
    for key in sorted(st.cells):
        j = st.get(key, "Q2 tightness").get(None)
        if j is None: continue
        surv = j["testable"] - j["broke_decision"]
        per.append(dict(kappa=key[0], eps_kw=key[1], d=key[2], n_states=j["n_states"], testable=j["testable"],
                        excluded_infeasible=j["excluded_infeasible"], excluded_floor=j["excluded_floor"],
                        broke_decision=j["broke_decision"], survived=surv, survived_listed=len(j.get("survived", [])),
                        broke_descriptive=j["broke_descriptive"], n_days=len(j.get("days", []))))
    # Error mode `worst` sets nhat = net - eps, so ub = nhat + eps = net: the replayed states do not depend on eps. Count each
    # (kappa, d) once for totals and bounds (found on P3 data 2026-12-17; per-cell rows stay in the CSV). If the eps copies of a
    # (kappa, d) ever differ, nothing is merged and the run says so.
    keyf = ("testable", "excluded_infeasible", "excluded_floor", "broke_decision", "broke_descriptive", "n_states")
    groups = {}
    for r in per: groups.setdefault((r["kappa"], r["d"]), []).append(r)
    identical = all(len({tuple(r[k] for k in keyf) for r in g}) == 1 for g in groups.values())
    uniq = [g[0] for g in groups.values()] if identical else per
    if not identical: print("analyse.py: Q2 eps copies differ; totals are NOT de-duplicated", file=sys.stderr)
    T = sum(r["testable"] for r in uniq); Sv = sum(r["survived"] for r in per)      # any survivor anywhere refutes (zero tolerance)
    nd = max([r["n_days"] for r in per] or [0])
    return dict(per=per, testable=T, testable_all_cells=sum(r["testable"] for r in per), eps_invariant=identical, n_distinct_cells=len(uniq),
                survived=Sv, share=Sv / T if T else float("nan"), upper=cp_upper(Sv, T), bound_day=zero_fail_bound(nd), n_days=nd,
                excl_inf=sum(r["excluded_infeasible"] for r in uniq), excl_floor=sum(r["excluded_floor"] for r in uniq),
                broke_desc=sum(r["broke_descriptive"] for r in uniq), decision="supported" if (T and Sv == 0) else ("refuted" if Sv else "no testable states"))


def stress(st):
    out = []
    for ctl, job in st.stress:
        for mode in sorted({x["mode"] for x in job["episodes"]}):
            ep = [x for x in job["episodes"] if x["mode"] == mode]; A = np.array([x["A"] for x in ep])
            out.append(dict(controller=ctl, mode=mode, episodes=len(ep), A_gt_tau=int((A > TAU_A).sum()),
                            A_max=float(A.max()) if len(A) else float("nan"), A_mean=float(A.mean()) if len(A) else float("nan")))
    return out


def q5(st, B):
    """DP3 sizing Q5 (descriptive): between-policy SD of per-policy mean daily litre contrasts (a) R*C - unshielded and
    (b) R*C - ff per family cell and d; two-way MoM ANOVA; 95% intervals by two-way bootstrap (policies and days)."""
    out = []; rng = np.random.default_rng(BOOT_SEED)
    for k, e in FAMILY:
        for d in (2, 6):
            key = (k, e, d); rl = st.get(key, "RL"); sh = st.get(key, "RL+Rstar_C posthoc"); ff = st.get(key, "RL+ff posthoc")
            lf = st.get(key, "LF").get(None); fj = st.get(key, "F").get(None)
            seeds = sorted(s for s in rl if s in sh and (s in ff or (not ff and fj is not None)))
            if len(seeds) < 2 or lf is None: continue
            maps = [(ar1_by_day(rl[s]), ar1_by_day(sh[s]), ar1_by_day(ff[s] if ff else fj)) for s in seeds]
            days = sorted(set.intersection(*[set(m) for t in maps for m in t]))
            lfm = float(np.mean([ar1_by_day(lf)[j] for j in days]))
            for lab, idx in (("a_RstarC_minus_unshielded", 0), ("b_RstarC_minus_ff", 2)):
                X = np.array([[m[1][j] - m[idx][j] for j in days] for m in maps])
                vp, vd, ve = anova_two_way(X); n, N = X.shape; bs = np.empty((B, 2))
                for b in range(B):
                    Xi = X[rng.integers(0, n, n)][:, rng.integers(0, N, N)]
                    p_, d_, _ = anova_two_way(Xi); bs[b] = (math.sqrt(p_), math.sqrt(d_))
                lo, hi = np.quantile(bs, [0.025, 0.975], axis=0)
                from scipy.stats import chi2                            # sensitivity (not pre-registered): MS_policy ~ chi2(n-1)
                ms_r = N * ((X.mean(1) - X.mean()) ** 2).sum() / (n - 1)
                c_lo = math.sqrt(max(0.0, (ms_r * (n - 1) / chi2.ppf(0.975, n - 1) - ve) / N))
                c_hi = math.sqrt(max(0.0, (ms_r * (n - 1) / chi2.ppf(0.025, n - 1) - ve) / N))
                out.append(dict(kappa=k, eps_kw=e, d=d, contrast=lab, n_policies=n, n_days=N, sd_policy=math.sqrt(vp),
                                sd_policy_lo=float(lo[0]), sd_policy_hi=float(hi[0]), sd_day=math.sqrt(vd), sd_day_lo=float(lo[1]),
                                sd_day_hi=float(hi[1]), sd_resid=math.sqrt(ve), LF_mean=lfm, sd_policy_share_LF=math.sqrt(vp) / lfm,
                                sd_policy_chi2_lo=c_lo, sd_policy_chi2_hi=c_hi))
    return out


def secondary(st, B):
    """Per cell and controller: G_S (95%), fuel, unadjusted fuel, U, F + 5U, starts, intervention rate, C-blocked rate,
    cannot-certify count, controller time; MPC exploratory stats (limit hits, gaps); in-loop minus post hoc."""
    rows, mpc_rows = [], []
    ctls = ["LF", "F", "RL", "RL+Rstar_C posthoc", "RL+ff posthoc", "RL inloop Rstar_C", "random+Rstar_C", MPC_NAME]
    for key in sorted(st.cells):
        for ctl in ctls:
            jobs = st.get(key, ctl)
            if not jobs: continue
            ep = [x for j in jobs.values() for x in j["episodes"] if x["mode"] == "ar1"]
            if not ep: continue
            f = np.array([x["fuel_adj"] for x in ep]); U = np.array([x["U"] for x in ep])
            rows.append(dict(kappa=key[0], eps_kw=key[1], d=key[2], controller=ctl, n_jobs=len(jobs), episodes=len(ep),
                             fuel_adj=f.mean(), fuel_unadj=float(np.mean([x["fuel"] for x in ep])), U=U.mean(),
                             F_plus_5U=float((f + 5 * U).mean()), starts=float(np.mean([x["starts"] for x in ep])),
                             intervention_rate=float(np.mean([x["interventions"] for x in ep])) / STEPS_PER_DAY,
                             c_blocked_rate=float(np.mean([x["c_blocked"] for x in ep])) / STEPS_PER_DAY,
                             c_blocked_total=int(sum(x["c_blocked"] for x in ep)), cannot_certify_total=int(sum(x["cannot_certify"] for x in ep)),
                             A_mean=float(np.mean([x["A"] for x in ep])), ctl_us_per_step=1e6 * float(np.mean([x["ctl_s"] for x in ep])) / STEPS_PER_DAY))
            if ctl == MPC_NAME:
                gaps = np.array([g for x in ep for g in x.get("mpc_gaps", [])], float)
                ab = np.array([g for x in ep for g in x.get("mpc_abs_gaps_L", [])], float)
                st_ = {kk: sum(x["mpc"].get(kk, 0) for x in ep) for kk in ("solves", "limit_hits", "no_incumbent", "interventions", "steps", "c_blocked")}
                gm = float(np.nanmedian(gaps)) if np.isfinite(gaps).any() else float("nan")
                gp = float(np.nanpercentile(gaps, 90)) if np.isfinite(gaps).any() else float("nan")
                mpc_rows.append(dict(kappa=key[0], eps_kw=key[1], d=key[2], days=len(ep), **st_,
                                     limit_hit_rate=st_["limit_hits"] / max(st_["solves"], 1), gap_median=gm, gap_p90=gp,
                                     abs_gap_median_L=float(np.nanmedian(ab)) if np.isfinite(ab).any() else float("nan"),
                                     abs_gap_p90_L=float(np.nanpercentile(ab, 90)) if np.isfinite(ab).any() else float("nan"),
                                     W1_gap_ok=bool(gm <= GAP_MED_MAX and gp <= GAP_P90_MAX)))
    return rows, mpc_rows


def g_curves(st, B):
    """Secondary G_S per shield per (kappa, eps), pooled over d, 95% two-way bootstrap; in-loop R* and in-loop minus post hoc
    (seeds 11-15); MPC exploratory classifier on the common MPC days (W3, DP3: reported, not tested)."""
    out, cls = [], []
    for k in (1.2, 1.0, 0.5):
        for e in (0.0, 13.0, 53.0, 92.0):
            for lab, ctl in (("Rstar_posthoc", "RL+Rstar_C posthoc"), ("inloop_Rstar", "RL inloop Rstar_C")):
                U = unit_matrices(st, k, e, ctl)
                if U is None: continue
                Dn = U["LF"] - U["RL"]; reps = two_way_means([U["SH"] - U["RL"], U["FF"] - U["RL"], Dn], B)
                for name, col in ((lab, 0), ("ff" if not U["ff_is_fallback"] else "ff_equals_F", 1)):
                    if lab == "inloop_Rstar" and col == 1: continue
                    g = ratio_reps(reps[:, col], reps[:, 2]); lo, hi = pct(g, LEVEL_95)
                    pt = float((U["SH"] - U["RL"]).mean() if col == 0 else (U["FF"] - U["RL"]).mean()) / float(Dn.mean()) if Dn.mean() > 0 else float("nan")
                    out.append(dict(kappa=k, eps_kw=e, shield=name, G=pt, lo=lo, hi=hi, n_units=len(U["units"]), n_days=len(U["days"]),
                                    exploratory=(k, e) in Q4_CELLS))
                if lab == "inloop_Rstar":
                    P = unit_matrices(st, k, e, "RL+Rstar_C posthoc", extra_seed_filter=lambda s: s in {u[1] for u in U["units"]})
                    if P is not None and P["SH"].shape == U["SH"].shape:
                        reps2 = two_way_means([U["SH"] - P["SH"], Dn], B); g = ratio_reps(reps2[:, 0], reps2[:, 1]); lo, hi = pct(g, LEVEL_95)
                        out.append(dict(kappa=k, eps_kw=e, shield="inloop_minus_posthoc", G=float((U["SH"] - P["SH"]).mean() / Dn.mean()) if Dn.mean() > 0 else float("nan"),
                                        lo=lo, hi=hi, n_units=len(U["units"]), n_days=len(U["days"]), exploratory=(k, e) in Q4_CELLS))
            # MPC exploratory classifier (5.3 + W1 + W3; DP3: reported, not tested)
            mp = {d: st.get((k, e, d), MPC_NAME).get(None) for d in (2, 6)}
            U = unit_matrices(st, k, e, "RL+Rstar_C posthoc")
            if U is None or not all(mp.values()): continue
            mdays = sorted(set.intersection(*[set(ar1_by_day(m)) for m in mp.values()]) & set(U["days"]))
            if not mdays: continue
            ix = [U["days"].index(j) for j in mdays]
            MP = np.array([[ar1_by_day(mp[u[0]])[j] for j in mdays] for u in U["units"]])
            RL, SH, LF = U["RL"][:, ix], U["SH"][:, ix], U["LF"][:, ix]; Dn = LF - RL
            reps = two_way_means([SH - RL, MP - RL, Dn], B)
            gR, gM = ratio_reps(reps[:, 0], reps[:, 2]), ratio_reps(reps[:, 1], reps[:, 2])
            (rlo, rhi), (mlo, mhi) = pct(gR, LEVEL_95), pct(gM, LEVEL_95)
            ok = np.isfinite(gR) & np.isfinite(gM)                      # difference only where both denominators are positive
            dlo, dhi = (pct((gR - gM)[ok], LEVEL_95) if ok.mean() >= 0.975 else (float("nan"), float("nan")))
            gaps = [g for d in (2, 6) for x in mp[d]["episodes"] for g in x.get("mpc_gaps", [])]
            gaps = np.array(gaps, float); gm = float(np.nanmedian(gaps)) if np.isfinite(gaps).any() else float("nan")
            gp = float(np.nanpercentile(gaps, 90)) if np.isfinite(gaps).any() else float("nan")
            gap_ok = gm <= GAP_MED_MAX and gp <= GAP_P90_MAX
            if not float(Dn.mean()) > 0: c = "undefined (saving not positive)"      # G undefined: no class (bug fix 2026-12-17)
            elif rhi < 0.5: c = "certificate cheap"
            elif mlo >= 0.5: c = "certificate costly" if gap_ok else "MPC inconclusive (gap)"
            elif rlo >= 0.5 and mhi < 0.5 and dlo > 0: c = "policy poor under the certificate"
            else: c = "unclassified"
            cls.append(dict(kappa=k, eps_kw=e, mpc_days=len(mdays), G_Rstar=float(SH.mean() - RL.mean()) / float(Dn.mean()) if Dn.mean() > 0 else float("nan"),
                            G_Rstar_lo=rlo, G_Rstar_hi=rhi, G_MPC=float(MP.mean() - RL.mean()) / float(Dn.mean()) if Dn.mean() > 0 else float("nan"),
                            G_MPC_lo=mlo, G_MPC_hi=mhi, diff_lo=dlo, diff_hi=dhi, gap_median=gm, gap_p90=gp, W1_gap_ok=gap_ok, cls=c,
                            label="EXPLORATORY (DP3): time-limited MILP, reported not tested"))
    return out, cls


FC_CTLS = [("LF", "LF", False), ("RL", "RL", True), ("Rstar_posthoc", "RL+Rstar_C posthoc", True), ("ff_posthoc", "RL+ff posthoc", True),
           ("ff_equals_F", "F", False), ("inloop_Rstar", "RL inloop Rstar_C", True), ("MPC", MPC_NAME, False)]


def fuel_curves(st, B):
    """Descriptive companion to the Q3 litre rule (added 2026-12-17 after P3, no decision): mean fuel-adjusted litres/day and
    unserved energy U (kWh/day) per controller and (kappa, eps), pooled over d. Learned controllers: two-way bootstrap over
    units (d, seed) and days; deterministic controllers (LF, F, MPC): mean over d per day, day bootstrap. Interval level by
    role: 98.75% at the kappa 1.2 family cells, 95% elsewhere. F is listed as 'ff_equals_F' only at kappa <= 1.0 (PROTOCOL 3.5)."""
    out = []
    for k in (1.2, 1.0, 0.5):
        for e in (0.0, 13.0, 53.0, 92.0):
            level = LEVEL_FAMILY if (k, e) in FAMILY else LEVEL_95
            for tag, ctl, learned in FC_CTLS:
                if tag == "ff_equals_F" and k == 1.2: continue
                rows_f, rows_u, days = [], [], None
                for d in (2, 6):
                    jobs = st.get((k, e, d), ctl)
                    for seed in sorted(jobs, key=lambda x: (x is None, x or 0)):
                        f, u = ar1_by_day(jobs[seed]), ar1_by_day(jobs[seed], "U")
                        days = set(f) if days is None else days & set(f); rows_f.append(f); rows_u.append(u)
                if not rows_f: continue
                days = sorted(days)
                F = np.array([[m[j] for j in days] for m in rows_f]); U = np.array([[m[j] for j in days] for m in rows_u])
                if not learned: F, U = F.mean(0, keepdims=True), U.mean(0, keepdims=True)
                reps = two_way_means([F, U], B)
                (flo, fhi), (ulo, uhi) = pct(reps[:, 0], level), pct(reps[:, 1], level)
                out.append(dict(kappa=k, eps_kw=e, controller=tag, n_units=F.shape[0], n_days=len(days), level=level,
                                fuel=float(F.mean()), fuel_lo=flo, fuel_hi=fhi, U=float(U.mean()), U_lo=ulo, U_hi=uhi,
                                role="family" if (k, e) in FAMILY else ("descriptive" if (k, e) in K10_DESCRIPTIVE else "exploratory"),
                                exploratory_controller=(tag == "MPC")))
    return out


def crossover(q3rows):
    """Secondary: adjacent eps levels at kappa 1.2 where the DeltaG point estimate changes sign; linear interpolation indicative."""
    r = sorted([x for x in q3rows if x["kappa"] == 1.2 and np.isfinite(x["dG"])], key=lambda x: x["eps_kw"])
    for a, b in zip(r, r[1:]):
        if (a["dG"] < 0) != (b["dG"] < 0):
            return a["eps_kw"], b["eps_kw"], a["eps_kw"] + (b["eps_kw"] - a["eps_kw"]) * (-a["dG"]) / (b["dG"] - a["dG"])
    return None


# ------------------------------------------------------------------------------------------------ output
def write_csv(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if not rows: open(path, "w").write(""); return
    keys = list(rows[0]);  [keys.append(k) for r in rows for k in r if k not in keys]
    def f(v):
        if isinstance(v, (bool, np.bool_)): return str(bool(v))
        if isinstance(v, (int, np.integer)): return int(v)
        if isinstance(v, (float, np.floating)):
            v = float(v); return "inf" if v == math.inf else ("-inf" if v == -math.inf else ("nan" if v != v else repr(round(v, 10))))
        return v
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, keys, lineterminator="\n"); w.writeheader(); [w.writerow({k: f(r.get(k, "")) for k in keys}) for r in rows]


def fmtnum(v, nd=2):
    if v is None or (isinstance(v, float) and v != v): return "n/a"
    if v == math.inf: return "$\\infty$"
    if v == -math.inf: return "$-\\infty$"
    return f"{v:.{nd}f}"


def sci(v):
    if v != v: return "n/a"
    m, ex = f"{v:.1e}".split("e"); return f"${m}\\times10^{{{int(ex)}}}$"


def analyse_stage(st, B, Bq5):
    q3rows = {}
    for (k, e) in FAMILY:
        c = q3_cell(st, k, e, LEVEL_FAMILY, B)
        if c: c["rule"], c["decision"] = q3_decide(c); c["role"] = "confirmatory (family, 98.75%)"; q3rows[(k, e)] = c
    for (k, e) in K10_DESCRIPTIVE + Q4_CELLS:
        c = q3_cell(st, k, e, LEVEL_95, B)
        if c:
            c["rule"], c["decision"] = "", "descriptive" if (k, e) in K10_DESCRIPTIVE else "exploratory (Q4)"
            c["role"] = "descriptive (kappa 1.0, 95%)" if (k, e) in K10_DESCRIPTIVE else "exploratory Q4 (95%)"; q3rows[(k, e)] = c
    g, cls = g_curves(st, B)
    gaps, cb, cc = [], 0, 0                                            # extended paper: stage totals (all R*C controllers, all modes)
    for key in st.cells:
        for ctl in Q1_CTLS + (MPC_NAME,):
            for job in st.get(key, ctl).values():
                for x in job["episodes"]:
                    cb += int(x["c_blocked"]); cc += int(x["cannot_certify"])
                    if ctl == MPC_NAME: gaps += [v for v in x.get("mpc_gaps", []) if v == v]
    totals = dict(c_blocked=cb, cannot_certify=cc, mpc_gap_median=float(np.median(gaps)) if gaps else float("nan"),
                  mpc_gap_p90=float(np.percentile(gaps, 90)) if gaps else float("nan"), mpc_decisions=len(gaps))
    sec, mpc = secondary(st, B)
    return dict(totals=totals, q1=q1(st), q2=q2(st), q3=q3rows, q5=q5(st, Bq5), stress=stress(st), g=g, cls=cls, sec=sec, mpc=mpc, fc=fuel_curves(st, B),
                cross=crossover(list(q3rows.values())), timing=st.timing)


def design_macros(N, results):
    """Design constants the paper needs (paper/numbers_placeholder.tex), each read from its frozen source; nothing typed."""
    import inspect, re, subprocess
    from experiments import design
    from experiments.sim import metrics
    from experiments.sim.mpc import RobustMPC
    # The hash recorded in .lab/gates.json can be absent from the published history after a rewrite. Cite instead the first commit
    # in HEAD's history whose .lab/gates.json shows G1 approved, and check its PROTOCOL.md equals the recorded commit's (if present).
    git = lambda *x: subprocess.run(["git", "-C", ROOT, *x], capture_output=True, text=True)
    rec = json.load(open(os.path.join(ROOT, ".lab", "gates.json")))["G1"]["commit"]
    approval = None
    for h in git("log", "--reverse", "--format=%h", "HEAD", "--", ".lab/gates.json").stdout.split():
        try:
            if json.loads(git("show", f"{h}:.lab/gates.json").stdout)["G1"]["status"] == "approved": approval = h; break
        except Exception: continue
    if approval:
        same = git("rev-parse", f"{approval}:PROTOCOL.md").stdout.strip() == git("rev-parse", f"{rec}:PROTOCOL.md").stdout.strip()
        anc = git("merge-base", "--is-ancestor", rec, "HEAD").returncode == 0
        N.add("PreregCommit", approval, note=f"first commit in HEAD history with G1 approved in .lab/gates.json; recorded G1 commit {rec[:7]} "
                                             f"{'is' if anc else 'is NOT'} in HEAD history; PROTOCOL.md identical: {same}")
    p = design.cell_params(design.KAPPA_LEVELS[0], 0.0, design.D_LEVELS[0])     # MinigridParams defaults; only kappa, eps, d vary
    assert p.eta_c == p.eta_d
    step_min = p.dt_h * 60
    for nm, v, f, note in (("StepMin", step_min, "{:.0f}", "time step, min (experiments/sim/params.py dt_h)"),
                           ("LoadPeakKW", p.load_peak_kw, "{:.0f}", "load peak, kW (params.py)"), ("PVkWp", p.pv_kwp, "{:.0f}", "PV, kWp (params.py)"),
                           ("BattKWh", p.batt_kwh, "{:.0f}", "battery, kWh (params.py)"), ("SocMinPct", 100 * p.soc_min_frac, "{:.0f}", "lower SoC limit, % (params.py)"),
                           ("EtaBatt", p.eta_c, "{:.2f}", "eta_c = eta_d (params.py)"), ("PinvKW", p.p_inv_kw, "{:.0f}", "inverter limit, kW (params.py)"),
                           ("HorizonSteps", p.horizon, "{:d}", "window H, steps (params.py)")):
        N.add(nm, v, fmt=f, note=note)
    cal = json.load(open(os.path.join(HERE, "design_calibration.json")))
    k = cal["kappa_levels"]; dl = sorted(cal["d_levels"])
    N.add("KappaHigh", k[0], fmt="{:.1f}", note="family kappa (design_calibration.json kappa_levels[0])")
    N.add("KappaOne", k[1], fmt="{:.1f}", note="descriptive kappa (kappa_levels[1])")
    N.add("DShort", dl[0], fmt="{:d}", note="d, steps (d_levels)"); N.add("DLong", dl[-1], fmt="{:d}", note="d, steps")
    N.add("DShortMin", dl[0] * step_min, fmt="{:.0f}", note="d x step, min"); N.add("DLongMin", dl[-1] * step_min, fmt="{:.0f}", note="d x step, min")
    cov = [v["day_coverage"] for v in cal["anchors"]["coverage_on_calibration"].values()]
    N.add("CovDayMinPct", 100 * min(cov), fmt="{:.0f}", note="whole calibration days inside eps (persistence), min over non-zero eps, %")
    N.add("CovDayMaxPct", 100 * max(cov), fmt="{:.0f}", note="same, max, %")
    assert metrics.TAU_A == TAU_A
    ex = math.log10(metrics.TAU_A); assert abs(ex - round(ex)) < 1e-12
    N.add("TauA", f"10^{{{int(round(ex))}}}", note=f"tau_A = {metrics.TAU_A!r} kWh (experiments/sim/metrics.py TAU_A; math mode)")
    m = re.search(r'"decision":\s*([0-9.]+)\s*\*\s*p\.step_energy_kwh', inspect.getsource(metrics.q2_day))
    N.add("DeltaFactor", float(m.group(1)), fmt="{:.2f}", note="Q2 cut in units of E_step (metrics.q2_day decision delta)")
    N.add("BonfLevel", 100 * LEVEL_FAMILY, fmt="{:.2f}", note="Bonferroni level, % (1 - 0.05/4)"); N.add("ConfLevel", 100 * LEVEL_95, fmt="{:.0f}", note="unadjusted level, %")
    N.add("MarginLitrePct", 1.0, fmt="{:.0f}", note="clause-3 litre margin m_L, % of mean LF fuel (q3_cell m_L = 0.01 x LF)")
    N.add("NSeeds", len(design.PPO_SEEDS), fmt="{:d}", note="PPO seeds per (kappa, eps, d) (experiments/design.py PPO_SEEDS)")
    nu = {c_["n_units"] for res in results.values() for (kk, ee), c_ in res["q3"].items() if (kk, ee) in FAMILY}
    N.add("NPolicies", nu.pop() if len(nu) == 1 else "/".join(map(str, sorted(nu))), note="policies per family cell pooled over d (from the data)")
    md = {r["days"] for res in results.values() for r in res["mpc"]}
    N.add("NDaysMPC", md.pop() if len(md) == 1 else "/".join(map(str, sorted(md))), note="MPC days per stage and cell (from the data)")
    qd = {res["q2"]["n_days"] for res in results.values()}
    N.add("NDaysQtwo", qd.pop() if len(qd) == 1 else "/".join(map(str, sorted(qd))), note="Q2 days per stage (from the data)")
    N.add("MPCTimeLimitS", inspect.signature(RobustMPC.__init__).parameters["time_limit"].default, fmt="{:.1f}", note="MPC time limit, s (experiments/sim/mpc.py RobustMPC default, used by scored.py)")
    import ast
    from experiments.sim.controllers import LoadFollowing
    N.add("SocMaxPct", 100 * p.soc_max_frac, fmt="{:.0f}", note="upper SoC limit, % (params.py soc_max_frac)")
    N.add("PVPR", p.pv_pr, fmt="{:.2f}", note="PV performance ratio (params.py pv_pr)")
    N.add("GenMinLoadPct", 100 * p.gen_min_frac, fmt="{:.0f}", note="generator minimum load, % of P_g (params.py gen_min_frac)")
    N.add("FuelSlope", p.fuel_a, fmt="{:.2f}", note="fuel slope a, L/kWh (params.py fuel_a)")
    N.add("FuelNoLoad", p.fuel_b_frac, fmt="{:.2f}", note="no-load fuel, L/h per kW rated (params.py fuel_b_frac)")
    N.add("FuelAdjRate", p.fuel_a / p.eta_c, fmt="{:.3f}", note="terminal-energy adjustment a/eta_c, L/kWh (metrics.adjusted_fuel)")
    N.add("VoLLLperKWh", p.voll_l_per_kwh, fmt="{:.0f}", note="reward value of lost load, L/kWh (params.py voll_l_per_kwh)")
    N.add("TerminalValue", p.terminal_value_l_per_kwh, fmt="{:.2f}", note="reward terminal value of stored energy, L/kWh (params.py)")
    a0, a1 = (int(x) for x in cal["calibration_seeds"].split("-"))
    N.add("NDaysCalib", a1 - a0 + 1, fmt="{:d}", note="calibration days (design_calibration.json calibration_seeds)")
    import power as _pw
    qm = re.findall(r"math\.ceil\(np\.quantile\([AN], ([0-9.]+)\)\)", inspect.getsource(_pw.eps_anchors)); assert len(set(qm)) == 1
    N.add("CalibQuantilePct", 100 * float(qm[0]), fmt="{:.0f}", note="quantile for eps_low/eps_real, % (analysis/power.py eps_anchors)")
    N.add("CovStepRealPct", 100 * cal["anchors"]["coverage_on_calibration"]["eps_real"]["step_coverage"], fmt="{:.1f}", note="calibration steps inside eps_real, % (design_calibration.json)")
    N.add("MarginPP", 100 * MARGIN, fmt="{:.0f}", note="clause-3 ratio margin, pp (PROTOCOL D2)")
    N.add("NBoot", _BOOT[0], fmt="{:,}", note="bootstrap replicates used in this run (two-way bootstrap)")
    N.add("NRandomSeeds", len(design.RANDOM_SEEDS), fmt="{:d}", note="random inner policies (design.RANDOM_SEEDS)")
    call = next(n for n in ast.walk(ast.parse(open(os.path.join(ROOT, "experiments", "train.py")).read()))
                if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "PPO")
    def _lit(v):                                                     # literal, or dict(...) call with literal keywords
        if isinstance(v, ast.Call) and getattr(v.func, "id", "") == "dict": return {q.arg: ast.literal_eval(q.value) for q in v.keywords}
        return ast.literal_eval(v)
    kw = {k_.arg: _lit(k_.value) for k_ in call.keywords if k_.arg in ("n_steps", "batch_size", "n_epochs", "learning_rate", "gamma", "gae_lambda", "policy_kwargs")}
    plan = list(csv.DictReader(open(os.path.join(ROOT, "experiments", "plan_jobs.csv"))))
    steps = lambda ph: {int(r["steps"]) for r in plan if r["phase"] == ph}
    sp, ss = steps("train_primary"), steps("train_secondary"); assert len(sp) == 1 and len(ss) == 1
    N.add("PPOStepsM", sp.pop() / 1e6, fmt="{:.1f}", note="PPO training steps, millions (experiments/plan_jobs.csv train_primary)")
    N.add("PPOStepsInloopM", ss.pop() / 1e6, fmt="{:.1f}", note="in-loop PPO steps, millions (plan_jobs.csv train_secondary, cut 3)")
    N.add("PPONSteps", kw["n_steps"], fmt="{:d}", note="PPO n_steps (experiments/train.py)"); N.add("PPOBatch", kw["batch_size"], fmt="{:d}", note="PPO batch_size (train.py)")
    N.add("PPOEpochs", kw["n_epochs"], fmt="{:d}", note="PPO n_epochs (train.py)")
    ex_ = math.floor(math.log10(kw["learning_rate"])); man = kw["learning_rate"] / 10 ** ex_
    N.add("PPOLR", f"{man:g}\\times10^{{{ex_}}}", note=f"PPO learning_rate {kw['learning_rate']!r} (train.py; math mode)")
    N.add("PPOGamma", kw["gamma"], fmt="{:.3f}", note="PPO gamma (train.py)"); N.add("PPOGAE", kw["gae_lambda"], fmt="{:.2f}", note="PPO gae_lambda (train.py)")
    arch = kw["policy_kwargs"]["net_arch"]; assert len(set(arch)) == 1
    N.add("PPOHidden", arch[0], fmt="{:d}", note=f"PPO MLP hidden width, {len(arch)} layers (train.py net_arch)")
    N.add("NSeedsInloop", len({r["seed"] for r in plan if r["phase"] == "train_secondary"}), fmt="{:d}", note="in-loop seeds per cell (plan_jobs.csv)")
    lf = inspect.signature(LoadFollowing.__init__).parameters
    N.add("LFMarginPct", 100 * lf["margin_frac"].default, fmt="{:.0f}", note="LF energy margin, % of battery (controllers.LoadFollowing default)")
    N.add("LFMinRun", lf["min_run"].default, fmt="{:d}", note="LF minimum run, steps (LoadFollowing default)")
    mp = inspect.signature(RobustMPC.__init__).parameters
    N.add("MPCHorizonSteps", mp["N"].default, fmt="{:d}", note="MPC horizon, steps (RobustMPC default)")
    N.add("MPCGapPct", 100 * mp["gap"].default, fmt="{:.1f}", note="MPC target relative MIP gap, % (RobustMPC default)")
    N.add("MPCGapRuleMedPct", 100 * GAP_MED_MAX, fmt="{:.0f}", note="W1 gap rule: median, % (PROTOCOL Deviations W1)")
    N.add("MPCGapRuleNinetyPct", 100 * GAP_P90_MAX, fmt="{:.0f}", note="W1 gap rule: p90, %")
    njobs = {ph: sum(1 for r in plan if r["phase"] == ph) for ph in ("train_primary", "train_secondary", "eval_P3", "eval_P4b_LOCKED_until_G2")}
    N.add("JobsTrainPrimary", njobs["train_primary"], fmt="{:d}", note="primary training jobs (plan_jobs.csv)")
    N.add("JobsTrainSecondary", njobs["train_secondary"], fmt="{:d}", note="in-loop training jobs (plan_jobs.csv)")
    N.add("JobsEvalStage", njobs["eval_P3"], fmt="{:d}", note=f"evaluation jobs, P3 (incl. stress and timing); held-out stage {njobs['eval_P4b_LOCKED_until_G2']}")
    N.add("JobsEvalHeld", njobs["eval_P4b_LOCKED_until_G2"], fmt="{:d}", note="held-out evaluation jobs (plan_jobs.csv)")
    N.add("JobsTotal", sum(njobs.values()), fmt="{:,}", note="all scored jobs in plan_jobs.csv")
    cap = re.search(r"hard cap ([0-9.]+) days wall", open(os.path.join(ROOT, "PROTOCOL.md")).read())
    N.add("ComputeCapDays", float(cap.group(1)), fmt="{:g}", note="compute cap, days wall (PROTOCOL.md section 8)")
    sec_, n_t, n_un = 0.0, 0, 0
    for r in plan:
        if r["controller"] == "timing benchmark" or r["phase"] not in njobs: continue
        dd = os.path.join(ROOT, "results", "scored_heldout" if r["phase"].startswith("eval_P4b") else "scored")
        f = os.path.join(dd, jname(r) + ".json")
        if not os.path.exists(f): n_un += 1; continue
        j = json.load(open(f)); w = j.get("wall_s", (j.get("train") or {}).get("train_wall_s"))
        if w is None: n_un += 1; continue
        sec_ += float(w); n_t += 1
    N.add("ComputeDaysUsed", sec_ / 2.0 / 86400, fmt="{:.2f}", note=f"LOWER BOUND: sum of per-job wall seconds (train_wall_s, wall_s) of {n_t} jobs / 2 workers / 86400; "
                                                                  f"{n_un} jobs without a timing field (Q2, stress) and earlier sessions of resumed jobs not counted")
    v = json.load(open(os.path.join(ROOT, "results", "validation.json")))["checks"]["V15"]; meas = v["measured"]
    low = min(int(kk[4:].split("_")[0]) for kk in meas)                          # keys pinv90_ar1, pinv120_worst, ...
    rows_ = [x for kk, x in meas.items() if kk.startswith(f"pinv{low}_")]
    dm = re.search(r"DEV days (\d+)-(\d+)", v["name"])
    N.add("PinvLowKW", low, fmt="{:d}", note="reduced inverter limit, kW (results/validation.json V15)")
    N.add("VfifteenFailDays", max(x["rstar_only_fail"] for x in rows_), fmt="{:d}", note="DEV days with A > tau_A under R* alone, max over error modes (validation.json V15)")
    N.add("VfifteenDevDays", int(dm.group(2)) - int(dm.group(1)) + 1, fmt="{:d}", note="DEV days checked (validation.json V15 name)")
    N.add("VfifteenMaxKWh", max(x["rstar_only_max_A"] for x in rows_), fmt="{:.2f}", note="largest A under R* alone, kWh (validation.json V15)")


def emit(N, res, tag, complete):
    S = tag
    q = res["q1"]
    N.add(f"QoneCertEpisodes{S}", q["n_certified"], fmt="{:,}", note=f"Q1 certified R*-shielded episodes (non-MPC), stage {S}")
    N.add(f"QoneCertDays{S}", q["n_days"], fmt="{:,}", note="Q1 distinct days with >= 1 certified episode (F7)")
    N.add(f"QoneFailures{S}", q["n_fail"], fmt="{:,}", note="Q1 certified episodes with A > 1e-6 kWh")
    N.add(f"QoneBoundDay{S}", q["bound_day"], fmt="{:.4f}", note="Q1 exact one-sided 95% upper bound per distinct day (headline)")
    N.add(f"QoneBoundEpisode{S}", q["bound_episode"], fmt="{:.1e}", note="Q1 per-episode bound (descriptive, pseudo-replicated)")
    N.add(f"QoneBoundCellDay{S}", q["bound_cell_day"], fmt="{:.1e}", note="Q1 per-cell-day bound (descriptive)")
    N.add(f"QoneDecision{S}", q["decision"], note="Q1 decision")
    N.add(f"QoneMaxACert{S}", q["max_A_certified"], fmt="{:g}", note="max avoidable shortfall A (kWh) over all certified R*-shielded episodes (non-MPC Q1 population)")
    N.add(f"QoneMpcCertEpisodes{S}", q["mpc_certified"], fmt="{:,}", note="exploratory: certified MPC episodes (DP3)")
    N.add(f"QoneMpcFailures{S}", q["mpc_fail"], fmt="{:,}", note="exploratory: certified MPC episodes with A > tau")
    q = res["q2"]
    N.add(f"QtwoTestable{S}", q["testable"], fmt="{:,}", note="Q2 distinct testable states (eps-invariant copies counted once)")
    N.add(f"QtwoDistinctCells{S}", q["n_distinct_cells"], fmt="{}", note="Q2 distinct (kappa, d) settings replayed"); N.add(f"QtwoSurvived{S}", q["survived"], fmt="{:,}", note="Q2 states that did not break at 1.05 E_step")
    N.add(f"QtwoUpper{S}", q["upper"], fmt="{:.1e}", note="Q2 exact 95% upper bound on the non-breaking share (descriptive, pseudo-replicated)")
    N.add(f"QtwoBoundDay{S}", q["bound_day"], fmt="{:.3f}", note="Q2 zero-failure bound per day (20 days)")
    N.add(f"QtwoExclInfeasible{S}", q["excl_inf"], fmt="{:,}", note="Q2 excluded: R* infeasible"); N.add(f"QtwoExclFloor{S}", q["excl_floor"], fmt="{:,}", note="Q2 excluded: floor")
    N.add(f"QtwoBrokeDescriptive{S}", q["broke_desc"], fmt="{:,}", note="Q2 states breaking at delta = 1e-3 kWh (descriptive)")
    N.add(f"QtwoDecision{S}", q["decision"], note="Q2 decision")
    for (k, e), c in sorted(res["q3"].items()):
        b = f"Qthree{KTAG[k]}{ETAG[e]}"
        N.add(f"{b}DeltaG{S}", fmtnum(c["dG"]) if np.isfinite(c["dG"]) else "undefined", note=f"Q3 DeltaG point ({c['role']}); undefined when S <= 0")
        und = not np.isfinite(c["dG"])                       # S <= 0: ratio undefined, interval not reported (F2)
        N.add(f"{b}DeltaGLo{S}", "undefined" if und else fmtnum(c["dG_lo"]), note=f"Q3 DeltaG lower bound at {c['level']:.4f}")
        N.add(f"{b}DeltaGHi{S}", "undefined" if und else fmtnum(c["dG_hi"]), note=f"Q3 DeltaG upper bound at {c['level']:.4f}")
        N.add(f"{b}DeltaF{S}", c["dF"], fmt="{:.1f}", note="Q3 litre contrast F_R*C - F_ff (L/day, fuel-adjusted)")
        N.add(f"{b}DeltaFLo{S}", c["dF_lo"], fmt="{:.1f}", note="lower"); N.add(f"{b}DeltaFHi{S}", c["dF_hi"], fmt="{:.1f}", note="upper")
        N.add(f"{b}Saving{S}", c["S"], fmt="{:.1f}", note="S = F_LF - F_RL (L/day)"); N.add(f"{b}SavingLo{S}", c["S_lo"], fmt="{:.1f}", note="S lower bound (switch)")
        N.add(f"{b}GRstar{S}", fmtnum(c["G_Rstar"]), note="G_R* (95%)"); N.add(f"{b}Gff{S}", fmtnum(c["G_ff"]), note="G_ff (95%; = fallback F at kappa <= 1.0)")
        lv = f"{100 * c['level']:.2f}%"
        N.add(f"{b}TLo{S}", c["t_lo"], fmt="{:.1f}", note=f"paired t-interval lower bound, {lv} ({c['role']})")
        N.add(f"{b}THi{S}", c["t_hi"], fmt="{:.1f}", note=f"paired t-interval upper bound, {lv}")
        N.add(f"{b}MDD{S}", c["MDD_L"], fmt="{:.1f}", note=f"minimum detectable litre difference, power 0.80, {lv}")
        if c["role"].startswith("confirmatory"):
            N.add(f"{b}Rule{S}", c["rule"], note="ratio or litre rule (F2 switch)")
        N.add(f"{b}Decision{S}", c["decision"], note="Q3 decision / role")
    ftag = {"LF": "Lf", "RL": "Rl", "Rstar_posthoc": "Rstar", "ff_posthoc": "Ff", "ff_equals_F": "Fallback", "inloop_Rstar": "Inloop", "MPC": "Mpc"}
    for r in res["fc"]:
        if (r["kappa"], r["eps_kw"]) not in FAMILY: continue
        b = f"{ftag[r['controller']]}{KTAG[r['kappa']]}{ETAG[r['eps_kw']]}"
        lab = " (exploratory controller)" if r["exploratory_controller"] else ""
        N.add(f"Fuel{b}{S}", r["fuel"], fmt="{:.0f}", note=f"mean fuel-adjusted L/day{lab}; {r['level']:.4f} CI in fuel_curves csv")
        N.add(f"Unserved{b}{S}", r["U"], fmt="{:.2f}", note=f"mean unserved energy kWh/day{lab}")
    t = res["totals"]
    N.add(f"MpcGapMedPct{S}", 100 * t["mpc_gap_median"], fmt="{:.1f}", note=f"exploratory MPC: median relative MIP gap over all {t['mpc_decisions']} logged decisions, %")
    N.add(f"MpcGapNinetyPct{S}", 100 * t["mpc_gap_p90"], fmt="{:.0f}", note="exploratory MPC: p90 relative MIP gap, %")
    N.add(f"CBlockedTotal{S}", t["c_blocked"], fmt="{:,}", note="steps where C (not R*) blocked an action, all (R*, C) controllers incl. MPC, all error modes; stress cell excluded")
    N.add(f"CannotCertifyTotal{S}", t["cannot_certify"], fmt="{:,}", note="forced steps where the fallback could not certify, same population")
    sec = {}
    for r in res["sec"]:
        if r["kappa"] == 1.2: sec.setdefault((r["controller"], r["eps_kw"]), []).append(r)
    for tag, ctl in (("Lf", "LF"), ("Rl", "RL"), ("Rstar", "RL+Rstar_C posthoc"), ("Ff", "RL+ff posthoc")):
        for e in (0.0, 13.0, 53.0, 92.0):
            rr = sec.get((ctl, e), [])
            if not rr: continue
            w = np.array([x["episodes"] for x in rr], float)                    # pooled over d (weighted by episodes)
            N.add(f"Starts{tag}KHigh{ETAG[e]}{S}", float(np.dot(w, [x["starts"] for x in rr]) / w.sum()), fmt="{:.1f}", note=f"generator starts per day, {ctl}, pooled over d")
            if tag == "Rstar":
                N.add(f"InterventionRstarKHigh{ETAG[e]}{S}", float(100 * np.dot(w, [x["intervention_rate"] for x in rr]) / w.sum()), fmt="{:.1f}",
                      note="share of steps the (R*, C) shield edited the policy action, %, pooled over d")
    ff = [r for r in res["sec"] if r["controller"] == "RL+ff posthoc" and (r["kappa"], r["eps_kw"]) in FAMILY]   # G3 red team MUST-1
    if ff:
        for nm, key, scale, f, note in (("Intervention", "intervention_rate", 100.0, "{:.0f}", "% of steps the forecast-free shield edits the policy action"),
                                        ("Starts", "starts", 1.0, "{:.1f}", "generator starts per day"), ("Fuel", "fuel_adj", 1.0, "{:.0f}", "fuel-adjusted L/day")):
            v = [scale * r[key] for r in ff]
            N.add(f"Ff{nm}Min{S}", min(v), fmt=f, note=f"RL + forecast-free post hoc, kappa 1.2 family cells, both d: min of per-(eps, d) means; {note}")
            N.add(f"Ff{nm}Max{S}", max(v), fmt=f, note=f"same, max; {note}")
    for r in res["q5"]:
        b = f"Qfive{KTAG[r['kappa']]}{ETAG[r['eps_kw']]}{DTAG[r['d']]}{'Unsh' if r['contrast'].startswith('a') else 'Ff'}"
        N.add(f"{b}SdPolicy{S}", r["sd_policy"], fmt="{:.1f}", note=f"Q5 between-policy SD, {r['contrast']} (L/day, descriptive)")
        N.add(f"{b}SdPolicyLo{S}", r["sd_policy_lo"], fmt="{:.1f}", note="95% lower"); N.add(f"{b}SdPolicyHi{S}", r["sd_policy_hi"], fmt="{:.1f}", note="95% upper")
        N.add(f"{b}SdDay{S}", r["sd_day"], fmt="{:.1f}", note="Q5 day SD (L/day)"); N.add(f"{b}ShareLF{S}", 100 * r["sd_policy_share_LF"], fmt="{:.1f}", unit="\\,\\%", note="SD_policy / mean LF fuel")
    for r in res["stress"]:
        who = "Rl" if "RL" in r["controller"] else ("Random" if "random" in r["controller"] else "Genoff")
        b = "Stress" + who + {"ar1": "ArOne", "worst": "Worst"}.get(r["mode"], "".join(ch for ch in r["mode"].title() if ch.isalpha()))
        N.add(f"{b}Episodes{S}", r["episodes"], fmt="{:,}", note="stress cell (outside the guarantee)")
        N.add(f"{b}Fail{S}", r["A_gt_tau"], fmt="{:,}", note="stress: episodes with A > tau"); N.add(f"{b}MaxA{S}", r["A_max"], fmt="{:.2f}", note="stress: max A (kWh)")
    if res["cross"]:
        N.add(f"CrossoverLo{S}", res["cross"][0], fmt="{:.0f}", note="crossover bracket eps* lower (kW), point-estimate sign change")
        N.add(f"CrossoverHi{S}", res["cross"][1], fmt="{:.0f}", note="crossover bracket upper"); N.add(f"CrossoverInterp{S}", res["cross"][2], fmt="{:.0f}", note="linear interpolation, indicative only")
    if res["mpc"]:
        lh = np.mean([r["limit_hit_rate"] for r in res["mpc"]]); N.add(f"MpcLimitHitRate{S}", 100 * lh, fmt="{:.0f}", unit="\\,\\%", note="exploratory MPC: mean limit-hit rate over cells")
        N.add(f"MpcGapOkCells{S}", sum(r["W1_gap_ok"] for r in res["mpc"]), fmt="{}", note="exploratory MPC: cells meeting the W1 gap rule")
    if res["timing"]:
        for kk, v in res["timing"]["impl"].items():
            t = "".join(w.capitalize() for w in kk.replace("_", " ").replace("rstar", "Rstar").split())
            N.add(f"Timing{t}MedianUs{S}", v["median_us"], fmt="{:.0f}", note="per-decision compute time median (us)")
            N.add(f"Timing{t}PninetynineUs{S}", v["p99_us"], fmt="{:.0f}", note="p99 (us)")
    N.add(f"InputsComplete{S}", "complete" if complete else "INCOMPLETE", note="all planned jobs present with planned day counts")


def results_md(path, results, complete_by_stage, overall):
    L = ["# RESULTS (generated by analysis/analyse.py; do not edit)", ""]
    L.append("Validation level: simulation only, synthetic PV and load data.")
    L.append(f"Q3 overall (F6): **{overall}**"); L.append("")
    for stg, res in results.items():
        L.append(f"## Stage {stg} ({'held-out' if stg == 'p4b' else 'evaluation'}) - inputs {'complete' if complete_by_stage[stg] else 'INCOMPLETE'}")
        q = res["q1"]; L.append(f"- Q1: {q['n_fail']} failures in {q['n_certified']} certified episodes over {q['n_days']} distinct days; "
                                f"95% upper bound per day {q['bound_day']:.4f}; decision **{q['decision']}**. Counterexamples: {len(q['counterexamples'])} (analysis/out/q1_counterexamples_{stg}.csv). MPC (exploratory): {q['mpc_fail']} of {q['mpc_certified']}.")
        q = res["q2"]; L.append(f"- Q2: {q['survived']} of {q['testable']} distinct testable states did not break ({q['n_distinct_cells']} distinct (kappa, d) settings; "
                                f"eps-invariant: {q['eps_invariant']}; {q['testable_all_cells']} counting each eps copy); upper bound {q['upper']:.2e}; decision **{q['decision']}**.")
        for (k, e), c in sorted(res["q3"].items()):
            dgs = f"{fmtnum(c['dG'])} [{fmtnum(c['dG_lo'])}, {fmtnum(c['dG_hi'])}]" if np.isfinite(c["dG"]) else "undefined (S <= 0)"
            L.append(f"- Q3 kappa {k} eps {e:g}: {c['role']}; DeltaG {dgs}, "
                     f"DeltaF {c['dF']:.1f} L/day [{c['dF_lo']:.1f}, {c['dF_hi']:.1f}], S {c['S']:.1f} (lower {c['S_lo']:.1f}), t [{c['t_lo']:.1f}, {c['t_hi']:.1f}], "
                     f"MDD {c['MDD_L']:.1f} L/day; rule {c['rule'] or '-'}; **{c['decision']}**")
        L.append(f"- Q5 (descriptive): {len(res['q5'])} rows in analysis/out/q5_{stg}.csv. Stress cell: analysis/out/stress_{stg}.csv. MPC (exploratory): analysis/out/mpc_{stg}.csv, mpc_class_{stg}.csv.")
        L.append("")
    open(path, "w").write("\n".join(L) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["p3", "p4b", "both"], default="both")
    ap.add_argument("--results", default=os.path.join(ROOT, "results", "scored"))
    ap.add_argument("--heldout-results", default=os.path.join(ROOT, "results", "scored_heldout"))
    ap.add_argument("--plan", default=os.path.join(ROOT, "experiments", "plan_jobs.csv"))
    ap.add_argument("--out", default=os.path.join(HERE, "out"))
    ap.add_argument("--numbers", default=os.path.join(ROOT, "paper", "numbers.tex"))
    ap.add_argument("--results-md", default=os.path.join(HERE, "RESULTS.md"))
    ap.add_argument("--boot", type=int, default=10000); ap.add_argument("--boot-q5", type=int, default=2000)
    ap.add_argument("--allow-incomplete", action="store_true")
    a = ap.parse_args(argv); _BOOT[0] = a.boot
    if a.stage == "p4b" and not g2_approved():
        print("analyse.py: REFUSED - held-out (P4b) analysis requires G2 approved in .lab/gates.json", file=sys.stderr); return 3
    plan = list(csv.DictReader(open(a.plan)))
    stages = ["p3"] if a.stage == "p3" else (["p4b"] if a.stage == "p4b" else ["p3"] + (["p4b"] if g2_approved() and os.path.isdir(a.heldout_results) else []))
    results, complete = {}, {}
    for stg in stages:
        rdir = a.results if stg == "p3" else a.heldout_results
        st = Stage(stg, rdir, plan); complete[stg] = st.complete
        if not st.complete:
            msg = f"{stg}: {len(st.missing)} missing jobs, {len(st.daycount_issues)} day-count issues"
            print("analyse.py: INCOMPLETE -", msg, file=sys.stderr)
            for x in (st.missing + st.daycount_issues)[:20]: print("   ", x, file=sys.stderr)
            if not a.allow_incomplete: return 2
        results[stg] = analyse_stage(st, a.boot, a.boot_q5)
    os.makedirs(a.out, exist_ok=True)
    for stg, res in results.items():
        write_csv(os.path.join(a.out, f"q1_{stg}.csv"), res["q1"]["per"]); write_csv(os.path.join(a.out, f"q1_counterexamples_{stg}.csv"), res["q1"]["counterexamples"])
        write_csv(os.path.join(a.out, f"q2_{stg}.csv"), res["q2"]["per"])
        write_csv(os.path.join(a.out, f"q3_{stg}.csv"), [res["q3"][k] for k in sorted(res["q3"])])
        write_csv(os.path.join(a.out, f"q5_{stg}.csv"), res["q5"]); write_csv(os.path.join(a.out, f"stress_{stg}.csv"), res["stress"])
        write_csv(os.path.join(a.out, f"g_curves_{stg}.csv"), res["g"]); write_csv(os.path.join(a.out, f"mpc_class_{stg}.csv"), res["cls"])
        write_csv(os.path.join(a.out, f"secondary_{stg}.csv"), res["sec"]); write_csv(os.path.join(a.out, f"mpc_{stg}.csv"), res["mpc"])
        write_csv(os.path.join(a.out, f"fuel_curves_{stg}.csv"), res["fc"])
    decs = {stg: {k: res["q3"][k]["decision"] for k in FAMILY if k in res["q3"]} for stg, res in results.items()}
    overall = q3_overall(decs)
    inputs = [os.path.relpath(a.results, ROOT) if os.path.isabs(a.results) and a.results.startswith(ROOT) else a.results, os.path.relpath(a.plan, ROOT) if a.plan.startswith(ROOT) else a.plan]
    N = Numbers(script=__file__, inputs=inputs)
    cal = json.load(open(os.path.join(HERE, "design_calibration.json")))
    for nm, v in zip(("EpsZero", "EpsLow", "EpsMid", "EpsReal"), cal["anchors"]["eps_levels_kw"]): N.add(f"Design{nm}", v, fmt="{:.0f}", note="eps level (kW), design_calibration.json")
    N.add("DesignNmax", cal["history_bounds"]["N_max_kw"], fmt="{:.2f}", note="N_max (kW)"); N.add("DesignRmax", cal["history_bounds"]["r_max_kw_per_step"], fmt="{:.2f}", note="r_max (kW/step)")
    N.add("DesignKappaU", cal["kappa_u"], fmt="{:.1f}", note="kappa_u")
    design_macros(N, results)
    for stg, res in results.items(): emit(N, res, STAGE_TAG[stg], complete[stg])
    N.add("QthreeOverall", overall, note="Q3 overall (F6 / DP3)")
    if "p3" in results and "p4b" in results:
        n = len(results["p3"]["q1"]["days"] | results["p4b"]["q1"]["days"])
        if results["p3"]["q1"]["n_fail"] == 0 and results["p4b"]["q1"]["n_fail"] == 0: N.add("QoneBoundDayPooled", zero_fail_bound(n), fmt="{:.4f}", note="Q1 per-day bound pooled over both stages")
        agree = all(decs["p3"].get(k) == decs["p4b"].get(k) for k in FAMILY)
        N.add("StagesAgreeQthree", "yes" if agree else "no", note="5.7: stages agree on every family cell")
    os.makedirs(os.path.dirname(a.numbers), exist_ok=True); N.write(a.numbers)
    results_md(a.results_md, results, complete, overall)
    print(f"analyse.py: stages {stages}; Q3 overall: {overall}; wrote {a.numbers}, {a.out}, {a.results_md}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
