# Claims-to-evidence table (paper-writer; draft of 2026-12-15, pre-G2, no scored result read)
Strength: SOURCED (lit/sources.csv row or gate file), DESIGN (PROTOCOL.md text), PENDING (macro from analysis/, not yet generated).
| # | Claim (location in main.tex) | Evidence | Strength |
|---|---|---|---|
| 1 | R* is a straightforward generalisation of Hussain Eq. (13) and of the sequent-peak rule, not a new formula (Intro bullet 1; Sec. III-B) | .lab/gates/G0_addendum_hussain.md; PROTOCOL.md:18-21; V8 PASS in results/validation.json | SOURCED |
| 2 | Special case: no generator credit, eps 0, unit efficiency, n-step window, non-negative net critical load gives Eq. (13) (Sec. III-B) | G0_addendum_hussain.md "Verdict"; Hussain Eq. (12) defines NL >= 0 | SOURCED |
| 3 | R* alone let avoidable shortfall through on [VfifteenFailDays]/[VfifteenDevDays] DEV days at P_inv [PinvLowKW] (Intro bullet 2; Sec. III-C) | PROTOCOL.md:22-26 (power.py shieldcheck, development data); macros PENDING | DESIGN/PENDING |
| 4 | With C, V15 passes on all [VfifteenEpisodesC] episodes (Sec. III-C) | results/validation.json V15 PASS; PROTOCOL.md 6.2 (40 episodes) | PENDING macro |
| 5 | No checked proof; soundness tested empirically (Sec. III-B, Limitations) | theory/ holds only checks/.gitkeep; G1 charter condition 6 | SOURCED |
| 6 | Nekoei: rollout under historical extreme levels/rates, no forecasts, battery power limit and emergency SoC reserve, no separate inverter limit, no PV (Sec. II) | sources.csv row 2; threat_check.md; G0_charter.md condition 6; quote N1-a in G0_novelty.md | SOURCED |
| 7 | Looney: iff boundary by definition, computed boundary conservative, offline with solver, hourly, excludes generator-start transients (Sec. II) | sources.csv row 32; G0_novelty.md L1-b, L1-e; landscape.md item 7 | SOURCED |
| 8 | Eichelbeck 2022/CommonPower: reachability + projection, robust safeguards/MPC, no diesel fuel (Sec. II) | landscape.md item 3; G0_novelty.md E1 | SOURCED |
| 9 | Load following is HOMER's default and common in deployed controllers (Intro) | sources.csv row 12 (Nair quote) | SOURCED |
| 10 | Naive forecaster keeps whole days inside eps on [CovDayMinPct]-[CovDayMaxPct]% of calibration days (Sec. IV setup) | analysis/design_calibration.json coverage_on_calibration | PENDING macro |
| 11 | Q3 low power; MDD [QthreeMDDLowL]/[QthreeMDDRealL] L/day; power to support at most [QthreePowerMax] (Sec. IV-C) | PROTOCOL.md Deviations (DP3 sizing); analysis/POWER.md | PENDING macro |
| 12 | Q1-Q5 answers, Table I, abstract sentences | analysis/ outputs not yet generated | PENDING |
| 13 | Instrument checks: all pass except V19e, V24; V25 not run (Sec. IV setup) | results/validation.json (read 2026-12-15) | SOURCED |
| 14 | Dry run touched [DryRunJobs] evaluation-day jobs, outputs removed unread (Sec. IV-F) | .lab/ALERTS.md AMBER 2026-12-08 experiment-lead (resolved) | PENDING macro |
