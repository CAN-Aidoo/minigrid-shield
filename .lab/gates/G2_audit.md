# G2 reproducibility audit (S3*): minigrid-shield

Auditor: reproducibility-auditor (independent, read-only; ran as a general-purpose agent following `agents/reproducibility-auditor.md` and `docs/AGENT_CONTRACT.md`)
Date: 2026-12-17 (UTC)
Audited commit: `8496264ed4df5f2afa9d04e276d3d51aa86cac2c` (fresh `git clone https://github.com/CAN-Aidoo/minigrid-shield /tmp/audit_clone`; same HEAD as the working tree, which the audit did not use)
Environment: Linux 6.18.44 x86_64, 2 vCPU, Python 3.13.18, numpy 2.5.3, scipy 1.18.1, matplotlib 3.11.2, pandas 3.0.5, pvlib 0.16.1. Re-runs used the venv `/tmp/rlvenv` (torch 2.15.0, stable-baselines3 2.9.2, gymnasium 1.4.0), which matches `experiments/requirements.txt`.
Scope: evaluation stage P3 only. No held-out (P4b) job, file or analysis was run or opened, because G2 is still open.
Auditor scripts (outside the repo): `/tmp/audit_scripts/{complete,codehash,devscan,indep,q3boot,pick,rerun}.py`

## Verdict: **PASS with findings** (no FATAL and no MAJOR findings; 7 MINOR)

Every check passed. The pipeline regenerates every result from a clean checkout. The only differences are the generated-file header and the timing-dependent statistics of the exploratory MPC. Every committed number that the audit recomputed matches. Nothing scored predates G1 or the protocol deviations. The held-out data was never touched. The minor findings (section 6) are about documentation and provenance hygiene. None of them changes a number or a decision.

| # | Check | Result |
|---|---|---|
| 1a | PROTOCOL.md frozen at G1 (87f75e3); changes after that are appends only | PASS |
| 1b | Deviations are author-approved where they say so; statistician confirmations exist | PASS |
| 1c | Plan SHA matches `experiments/PLAN.md` and regenerates | PASS |
| 1d | Scored JSONs carry provenance manifests with code hashes | PASS (finding m1) |
| 1e | Disclosed incidents (dry run on evaluation days, MPC stall) are recorded in `.lab/ALERTS.md` | PASS |
| 2a | Every non-P4b plan row has a valid .json and a matching .done (SHA-256) | PASS (980/980) |
| 2b | No held-out day (>= 1,000,000) appears in any results file | PASS |
| 2c | No evaluation day appears in pilot or development files after G1, except the disclosed dry run | PASS |
| 3a | `make analysis figures` regenerates `numbers.tex` and `analysis/out/*.csv` byte-identically | PASS (header line only; finding m2) |
| 3b | 6 random scored jobs re-run from scratch match the committed rows | PASS (MPC: physical rows match, timing-dependent statistics differ; finding m3) |
| 4a | 10+ macros match an independent computation | PASS (22/22) |
| 4b | Q3 decision path (S <= 0 -> litre rule; t guard; Bonferroni 98.75%) | PASS |
| 4c | Q1/Q2 counts (Q2 = 9,508 distinct states) | PASS |
| 5 | `labcheck.py` | PASS (0 errors, 1 warning) |

## 1. Provenance

**1a. Protocol freeze.** Commit `87f75e3` ("G1 approved by the author: PROTOCOL.md frozen") changes only `.lab/GATE_LOG.md` and `.lab/gates.json`, so PROTOCOL.md at G1 is the version from `0c265317`/`ebed2b8`. The G1 approval recorded in `gates.json` names commit 0c265317, the parent of 87f75e3.
- Command: `git diff 87f75e3 HEAD -- PROTOCOL.md`. Result: one hunk `@@ -410,3 +410,7 @@`, **4 insertions, 0 deletions**. All 4 inserted lines are appended under `## Deviations` (end of file, lines 413-416).
- Commits that touched PROTOCOL.md after G1: `d117d83` (DP1(a)+DP2), `ca65ed6` (statistician confirmation), `ad65b71` (DP3), `45c04a4` (DP3 sizing). Each adds 1 line.
- PROTOCOL.md sha256 at HEAD: `192067b713b9...`. This is identical at every reachable manifest commit (see 1d).

**1b. Approvals.** Each of the three author-approved deviations quotes the author's chat message verbatim. The audit compared each quote character for character with the author's messages as relayed to it:
- DP1(a)+DP2: "Approve deviation DP1(a) + DP2: MPC uses the incumbent at the 1.0 s limit ... statistician to confirm." Matches.
- DP3: "approve: MPC exploratory, re-size days for Q3". Matches.
- DP3 sizing: "Approve DP3 sizing: N = 700 per stage, 8 seeds, ... Then launch scored runs." Matches.

Statistician confirmations exist at `analysis/POWER.md:259` ("Deviation confirmation (DP1(a) + DP2, 2026-12-08)") and `analysis/POWER.md:343` ("DP3 sizing (2026-12-08)"). The G0 and G1 approvals in `.lab/GATE_LOG.md` say they were typed by the author and run by the Research Director, because the slash command was not installed. This is disclosed.

**1c. Plan.** `sha256sum experiments/plan_jobs.csv` gives `08f139f3bd89ed29...`. This equals the value in `experiments/PLAN.md:70`. Regenerating the plan in a copy of the clone (`python3 -I experiments/plan.py --cut1 --cut2 --cut3 --cut4 --cut5 --dp3 --ndays 700`) gives the same SHA. The plan has 1,704 rows: train 252, eval_P3 728, eval_P4b (locked) 724.

**1d. Manifests.** All 981 JSONs in `results/scored/` have a `manifest` with `git_commit` and `file_sha256` (24 code files plus `analysis/design_calibration.json`). This count includes `timing_benchmark` and `validation_quick`.
- 957 jobs: the recorded commit exists, and every code hash equals the blob at that commit (`codehash.py`). At every one of these commits, PROTOCOL.md is `192067b7`, the plan is `08f139f3` and G1 is `approved`.
- 24 jobs record commits that are not in the published history (`ba9b7944`, `3d84e94c`, `bd3570bc`, `33865670`, `27ea741d`, `357c9c8e`). These were probably local commits rewritten by `pull --rebase`; see finding m1. Their code hashes still match a published code state.
- All 981 manifests fall into exactly **2 code states**:
  - 394 jobs (2026-12-08T16:50 to 2026-12-14T10:34): code identical to `a9c9f69`.
  - 587 jobs (from 2026-12-14T10:42): code identical to HEAD, i.e. `de584b3`, the per-day checkpoint fix.
  - The two states differ only in `experiments/jobs.py` and `experiments/scored.py`. Re-run job 0342 (first code state) under HEAD code gives identical rows (section 3b), which supports the claim of "identical rows".
- 978 of 981 manifests have `git_dirty: true`. `provenance.py` sets this from `git status --porcelain`, so untracked result files written during the run also count as dirty. The code-hash check above is the stronger evidence.

**1e. Incidents on record** (`.lab/ALERTS.md`):
- AMBER 2026-12-08: dry run of scored.py on EVALUATION days 500-599, files removed (RESOLVED). The outputs were committed in `4951bd7` and deleted in `a9c9f69`. The audit's scan (2c) finds exactly these 3 files.
- AMBER 2026-12-14: scored driver stalled about 38 sessions; fixed by per-day checkpoint (RESOLVED).
- AMBER 2026-12-17: Q2 replay is eps-invariant (9,508, not 38,032).

There is no open RED.

**Timeline.**

| Event | Time (UTC) |
|---|---|
| G1 approved | 2026-12-08T09:45:21Z |
| Last deviation (DP3 sizing, 45c04a4) | 14:59:26 |
| Plan commit a9c9f69 | 15:28:45 |
| First scored manifest | 2026-12-08T16:50:46 |
| First scored-results commit (6c7172a) | 17:04:02 |
| Last scored manifest | 2026-12-17T09:31:59 |

Analysis code history:
- `d7ba01d` (2026-12-15 02:03): blind pipeline, tested on synthetic fixtures.
- `a60fe59` and `ce71f45` (2026-12-17): runs on the complete P3 data.
- The Q1 and Q3 decision code (`q1`, `q3_cell`, `q3_decide`, `q3_overall`, constants `BOOT_SEED`, `LEVEL_FAMILY`, `MARGIN`) is unchanged since `d7ba01d`. Checked with `git diff d7ba01d HEAD -- analysis/analyse.py`: the hunks touch only q2, q5, g_curves, fuel_curves and emit/results_md.

## 2. Completeness

Script `complete.py`, using the same `jname` rule as `scored.py`:

**2a.** **980 of 980** non-P4b rows (192 train_primary, 60 train_secondary, 728 eval_P3) have a `.json` and a `.done`, and the `.done` content equals the sha256 of the `.json`.
- Row 0601 "timing benchmark" is stored as `timing_benchmark.json`/`.done` (SHA matches, `bf8e966c...`), not under its plan name.
- No P4b file exists.
- There are 2 JSONs outside the plan: `timing_benchmark.json` and `validation_quick.json` (labelled "VALIDATION (development seeds only ...)", finding m4).

**2b.** Every integer in the 1,000,000-1,001,999 range in any results JSON, manifests excluded, is the training field `steps: 1000000` (504 hits, all under that key). No `day`/`days` value is >= 1,000,000. `heldout/` holds only README.md, last changed in `a9c9f69` (the seed ranges were updated for DP3 sizing); no data was generated.

**2c.** The set of evaluation days in the scored JSONs equals {500-599, 800-999, 2000-2399} plus the Q2 days {600-619}, exactly as planned. `devscan.py` checked every JSON/JSONL that any post-G1 commit added or modified under `results/pilot`, `experiments/pilot*` and the validation files, looking for evaluation days (500-619, 700-709, 800-999, 2000-2399). Hits:
- Only `results/pilot/scored_dryrun/0012/0013/0014_*stress*` in `4951bd7`, which is the disclosed dry run.
- They were deleted in `a9c9f69`. The current `scored_dryrun/` uses days 250-259.

## 3. Reproduction

**3a.** `make analysis figures` in the clone exited 0 in 37 s, and `git status` afterwards showed only ` M paper/numbers.tex`.
- The diff is line 1 only, the generated header: committed "at 2026-12-17T19:23:30Z from commit a60fe59-dirty", regenerated "at 2026-12-17T19:31:27Z from commit 8496264".
- The body (lines 2-329, 327 macros) is byte-identical: sha256 `72333b37bc9a...` for both.
- All 11 `analysis/out/*.csv`, `analysis/RESULTS.md` and the 5 figure PDFs (with `SOURCE_DATE_EPOCH`) are byte-identical to the committed versions.
- `make test-analysis`: 9 passed.

**3b.** Six jobs were drawn with `numpy.random.default_rng(20261217)` (`pick.py`):
- One draw from each required category, in the order RL+Rstar_C posthoc, random+Rstar_C, robust MPC, Q2.
- Then 2 draws from the remaining eval_P3 rows, excluding MPC, stress and timing.

Each job was re-run with the committed `scored.run_job` into `/tmp/audit_rerun/<order>/`, loading the committed PPO zips via a symlink. The comparison excludes `ctl_s`, `wall_s`, the manifest and solve-time fields.

| Job | Rows re-run | Identical | Note |
|---|---|---|---|
| 0923 RL+Rstar_C posthoc k1.0 e13 d6 s18 | 900 | 900 | ar1 700 + worst 100 + bang 100 |
| 0342 random+Rstar_C k0.5 e0 d6 s22 | 2,800 | 2,800 | committed under the pre-checkpoint code state, re-run with HEAD code |
| 0914 random+Rstar_C k0.5 e53 d6 s23 | 2,800 | 2,800 | |
| 0787 Q2 tightness k1.0 e0 d2 | whole object | identical | |
| 0729 Q2 tightness k0.5 e13 d2 | whole object | identical | |
| 0462 robust MPC k0.5 e53 d2 (days 500-501 only) | 2 | 0 strictly / 2 physically | see below |

MPC detail: `certified`, `A`, `U`, `U_F`, `starts`, `interventions`, `c_blocked` and `cannot_certify` are identical on both days. `fuel` and `fuel_adj` agree to the last floating-point digit: day 500 gives 353.88592860513614 vs 353.8859286051361, day 501 is identical. The time-limited MILP statistics differ:
- Limit hits: 37 vs 41 on day 500, 3 vs 5 on day 501.
- Per-decision logged gaps: 25 of 288 differ on day 500, 2 of 288 on day 501.

The cause is the 1.0 s wall-clock limit (`experiments/sim/mpc.py:90`). This is expected and is finding m3.

## 4. Analysis integrity

**4a.** `indep.py` is the audit's own loader and arithmetic; it does not import `analyse.py`. It checked **22 macros**, all MATCH at relative 1e-9 against the `raw=` values:
- Q1: `QoneCertEpisodesEval` 401,912; `QoneFailuresEval` 0; `QoneCertDaysEval` 700; `QoneBoundDayEval` 0.004270473 (= 1 - 0.05^(1/700)); `QoneMpcCertEpisodesEval` 297.
- Q2: `QtwoTestableEval` 9,508; `QtwoExclFloorEval` 25,052; `QtwoSurvivedEval` 0; `QtwoDistinctCellsEval` 6.
- Fuel: `FuelLfKHighEZeroEval` 246.4229; `FuelRstarKHighERealEval` 545.9422; `FuelFfKHighERealEval` 651.7004.
- Q3: `QthreeKHighE{Zero,Low,Mid,Real}DeltaFEval` -408.88 / -440.90 / -332.10 / -105.76, and `...SavingEval` -2.778 / -4.620 / -19.628 / -30.664.
- Q5: `QfiveKHighERealDTwoFfSdPolicyEval` 110.159 and `...SdDayEval` 94.197, from the audit's own method-of-moments two-way ANOVA.

**4b. Q3 decision path.**

Code (`analysis/analyse.py:203-216`) against PROTOCOL 5.3 lines 240-244 plus the DP3-sizing guard:
- If `S_lo > 0`, the ratio rule applies; otherwise the litre rule with m_L = 0.01 x mean LF fuel.
- Supported if hi < 0.
- Refuted only if lo > 0, pt > m, **and** the paired t-interval lower bound is > 0 (otherwise "inconclusive (t guard)").
- Within margin if hi < m; otherwise inconclusive.
- Level is `LEVEL_FAMILY = 1 - 0.05/4` (98.75%) at the 4 family cells (`level` column = 0.9875 in `q3_p3.csv`); 95% elsewhere.
- Bootstrap: 10,000 replicates, seed 20261208, two-way (policies and days), as pre-registered.

Independent check (`q3boot.py`): the audit's own two-way index bootstrap (different RNG scheme, seed 777, 10,000 reps) on 16 units x 700 days per family cell. The t-interval is from `indep.py` (df 15).

| eps | S lo (mine / committed) | ΔF 98.75% CI (mine / committed) | t-interval | m_L | Rule | Decision |
|---|---|---|---|---|---|---|
| 0 | -7.42 / -7.39 | [-458.6, -359.4] / [-458.9, -362.4] | [-466.2, -351.6] | 2.464 | litre | supported |
| 13 | -9.63 / -9.48 | [-509.5, -372.0] / [-511.8, -372.6] | [-523.9, -357.9] | 2.467 | litre | supported |
| 53 | -27.70 / -27.71 | [-407.2, -272.4] / [-404.8, -272.7] | [-411.5, -252.7] | 2.372 | litre | supported |
| 92 | -39.82 / -39.79 | [-166.1, -59.1] / [-165.8, -58.9] | [-169.3, -42.2] | 2.271 | litre | supported |

- All four rules and decisions match. The t guard is not exercised because no cell reaches the refutation branch.
- Q3 overall = "supported at P3 (provisional)" per `q3_overall` (all 4 family cells supported; held-out confirmation pending).

Observation for the G2 packet (not an audit defect): S is negative at every family cell, i.e. the unshielded policy burns more fuel than LF. The give-back ratio ΔG is therefore undefined everywhere, and "supported" rests on the litre rule. That rule says only that the R*-shielded policy uses less fuel than the forecast-free shielded policy. The paper must say this plainly.

**4c.** Q1 and Q2 counts are reproduced as listed in 4a.
- Q2: the 24 eps cells collapse to 6 (kappa, d) settings with identical (testable, excluded_floor, broke_decision, n_states) tuples. The audit's script asserts this.
- Q2: survivors are counted over all 24 copies (0).
- Q1: 0 counterexamples (`q1_counterexamples_p3.csv` is empty).

## 5. labcheck

`python3 -I /home/claude/canlabs-research-os/tools/labcheck.py /tmp/audit_clone`: **0 errors, 1 warning**.
- WARN typed-numbers: `paper/numbers_placeholder.tex:122,123,129,156`. These are comments in the placeholder file, a G3 matter.
- Budget line reads "11/12 instances" although HEAD's commit message says "auditor spawn (12/12)" (finding m7).

## 6. Findings (all MINOR; owner in brackets)

- **m1** [experiment-lead]: 24 job manifests record commits that are not in the published history.
  - Affected commits: `ba9b7944`, `3d84e94c`, `bd3570bc`, `33865670`, `27ea741d`, `357c9c8e`.
  - Cause: `pull --rebase` in `scored.py:commit()` rewrites the local commits. The parallel branch `origin/stale-local-main-20261212` duplicates history.
  - Code hashes still tie every job to a published code state, so provenance holds. Record `file_sha256` as the binding provenance in the paper's reproducibility note.
  - `git_dirty` is always true because untracked results count. Consider excluding `results/`.
- **m2** [statistician]: the committed `paper/numbers.tex` header says it was generated "from commit a60fe59-dirty", i.e. from an uncommitted tree. The body reproduces exactly from HEAD. Regenerate and commit from a clean tree so the header names a real commit.
- **m3** [experiment-lead / statistician]: robust-MPC statistics are not bit-reproducible.
  - Affected statistics: limit-hit counts, logged MIP gaps and possibly, in rare cases, actions. They depend on host speed (1.0 s wall-clock limit).
  - The MPC is exploratory (DP3), so no decision is affected. The paper should say that MPC limit-hit and gap figures are host-dependent.
- **m4** [experiment-lead]: `results/scored/validation_quick.json` (2026-12-14) is a development-seed validation output stored in the scored-results directory. The analysis ignores it, because it is not in the plan. Move it to `results/` or `results/pilot/`. The timing row 0601 is saved as `timing_benchmark.json`, not under its plan job name.
- **m5** [protocol-architect / statistician]: analysis changes made after the P3 data were visible are not entered as dated PROTOCOL deviations.
  - The changes: the Q2 de-duplication, which changes a headline count from 38,032 to 9,508; the MPC classifier "undefined" fix; the new `fuel_curves` descriptive table; the Q5 chi-square sensitivity.
  - They are disclosed in the AMBER alert and in code comments, and no Q1 or Q3 decision code changed.
  - Append a dated deviation, and list `fuel_curves` and the Q5 chi-square as post hoc or exploratory in the paper.
- **m6** [project-coordinator]: `.lab/DEVIATIONS.md` ("mirror of PROTOCOL.md ## Deviations") has a header but no rows. It is missing all four post-G1 deviations.
- **m7** [project-coordinator / release-manager]:
  - `heldout/README.md` still says evaluation seeds are "all < 1,000", but evaluation days now include 2000-2399. The held-out seeds remain disjoint, so this is only stale wording.
  - The labcheck budget count (11/12) disagrees with the HEAD commit message (12/12).

No RED or AMBER line was added to `.lab/ALERTS.md`, because the brief limits writes to this file. If the Director wants m5 on the algedonic channel, it is an AMBER-level item.

## 7. For the G2 decision

The results reproduce from a clean checkout, and nothing scored predates the frozen protocol or its approved deviations. G2's approval condition is met for P3. The P4b held-out run remains to be done after approval: 724 rows in `plan_jobs.csv`, currently locked by `scored.py`/`g2_status()`.
