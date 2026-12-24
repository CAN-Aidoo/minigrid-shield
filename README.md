![Fuel and load shed versus forecast error bound, synthetic simulation (banner generated from paper/numbers.tex by figures/scripts/make_banner.py)](assets/banner.png)

# A Closed-Form Reserve Certificate for Learned Minigrid Dispatch

**Sound in simulation, costly at realistic forecast error.** A one-line battery-reserve check, plus a generator-commitment
condition, stops a learned dispatcher for an off-grid solar-battery-diesel minigrid from causing any shortfall that switching the
generator on would have prevented. Its fuel price is small when forecasts are good and large when they are naive.

Clement Aidoo, CANLABS (Accra, Ghana) · ORCID [0009-0005-6893-2677](https://orcid.org/0009-0005-6893-2677) ·
Validation level: **synthetic simulation only** (no real minigrid data or hardware) · Preprint: [doi:10.31224/9162](https://doi.org/10.31224/9162) (engrXiv, not peer reviewed) · Archive: [![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25422336.svg)](https://doi.org/10.5281/zenodo.25422336)

| | |
|---|---|
| Letter (IEEE L-CSS submission, 6 pages) | [`paper/main.pdf`](paper/main.pdf) |
| Extended version (all details) | [`paper/extended/main_ext.pdf`](paper/extended/main_ext.pdf) |
| Pre-registered protocol, frozen before any scored run | [`PROTOCOL.md`](PROTOCOL.md) (commit `1069edc`, see [`.lab/gates/PROVENANCE.md`](.lab/gates/PROVENANCE.md)) |
| All results in one page (generated) | [`analysis/RESULTS.md`](analysis/RESULTS.md) |

---

## 1. The problem in plain words

An off-grid minigrid has solar panels, a battery and a diesel generator. A generator does not start instantly: it needs a few
minutes (the *start delay* `d`). If the battery runs low while the generator is still starting, customers lose power. A learned
(reinforcement-learning) controller that saves fuel by using the battery aggressively can walk into exactly that trap.

This project asks: **how much battery must be kept in reserve so that the "switch the generator on now" fallback can always
cover demand, given a forecast that may be wrong by up to `ε` kW per step, and what does that safety cost in fuel?**

## 2. The answer (both stages agree)

The study was run on an **evaluation stage** (700 synthetic days) and confirmed once on a **held-out stage** (700 fresh days),
with 16 trained policies per setting.

| Question | Result |
|---|---|
| **Q1 Soundness**: does the certified controller ever cause an avoidable shortfall? | **No.** 0 in 401,912 certified episodes (evaluation) and 0 in 400,806 (held-out). |
| **Q2 Tightness**: can the reserve be lowered? | **No.** Lowering it by just over one step's energy broke every testable state (9,508 and 9,176). |
| **Q3 Price**: what does certification cost compared with a forecast-free shield? | It used 106-441 L/day **less** fuel in all four pre-registered cells at both stages, **but** the forecast-free shield kept the generator on all day, so this is a comparison against a fully conservative alternative, not a tuned one. |
| What it costs in absolute terms | Nearly free with good forecasts (about 251 vs 246-249 L/day); more than double the fuel with a naive day-ahead forecaster (about 546 vs 258 L/day). |
| Honest negative | The learned (PPO) policies **saved no fuel** compared with the simple load-following rule, so the planned "give-back of the RL saving" was undefined and the frozen litre rule decided Q3. The load-following rule looks cheap at large forecast error only because it sheds load. |

Theory: Proposition 1 (soundness in the simulation model) and Proposition 2 (minimality with respect to the fallback) are proved in
the papers and in [`theory/proof.md`](theory/proof.md), independently re-derived in [`theory/REVIEW.md`](theory/REVIEW.md), and
checked numerically by [`theory/check_proof.py`](theory/check_proof.py).

## 3. The idea in one picture

```
forecast  u = n̂ + ε  ──►  R* (reserve)  +  C (commitment)  ──►  shield  ──►  plant (PV, battery, inverter, diesel)
                              ▲                                 ▲
                              │                                 └── proposed action from the learned policy
                              └── closed form, O(H): largest cumulative energy deficit of the fallback over the window
```

* **R\*** is the battery energy the fallback needs to ride out the worst case allowed by the forecast bound. It generalises
  Hussain et al.'s n-interval reserve cut and the classical sequent-peak storage rule; it is **not** claimed as a new formula.
* **C** starts the generator early whenever demand could exceed the inverter's power while the generator is still starting
  (an energy reserve alone cannot fix a power limit; this gap was found during development, before any scored run).
* **The shield** passes the policy's action if the next state still satisfies R\* and C; otherwise it tries milder actions and,
  as a last resort, applies the fallback exactly.

## 4. Repository map

```
PROTOCOL.md            pre-registered questions, decision rules, design; dated Deviations at the end
paper/                 main.tex (6-page letter), extended/main_ext.tex, refs.bib, numbers.tex (GENERATED), CLAIMS.md, AUTHOR_CHECKS.md
experiments/
  sim/                 the simulator: params.py (all constants), plant.py (battery/inverter/generator), scenario.py
                       (synthetic PV + load + forecast errors), reserve.py (R*, C, shields), mpc.py (robust MPC),
                       controllers.py (load following, fallback), env.py (RL environment), metrics.py (A, Q2 replay)
  design.py            the experimental grid and the frozen seed/day ranges
  train.py             PPO training (Stable-Baselines3)
  scored.py            the resumable job driver that produced results/ (one JSON + .done marker per job)
  plan_jobs.csv        the frozen job list (1,704 jobs, randomised order)
  validate.py          instrument checks V1-V26 -> results/validation.json
analysis/
  analyse.py           applies PROTOCOL decision rules -> analysis/out/*.csv, RESULTS.md, paper/numbers.tex
  figures.py           all figures -> analysis/out/fig/*.pdf
  POWER.md, power.py   power analysis, independent statistician review and countersigns
theory/                proof.md / proof.tex, REVIEW.md (independent check), check_proof.py (numerical lemma checks)
results/
  scored/              evaluation-stage job outputs (and trained PPO policies)
  scored_heldout/      held-out-stage job outputs (run once, after gate G2)
lit/                   literature map (sources.csv with verbatim quotes, landscape.md)
audit/                 citation verification (citations.csv, CITATIONS.md)
.lab/                  research-process records: gates and their packets, alerts, deviation index, budget
heldout/README.md      definition of the held-out set (seeds), written before it was generated
```

## 5. Reproduce

Requirements: Linux or macOS, Python 3.11+ (tested on 3.13), about 0.5 GB of disk for `results/` (plus about 5 GB if you install PyTorch to re-run training), LaTeX for the PDFs.

```bash
git clone https://github.com/CAN-Aidoo/minigrid-shield && cd minigrid-shield
python3 -m venv .venv && . .venv/bin/activate
pip install -r experiments/requirements.txt matplotlib

make test-analysis   # analysis tests on synthetic fixtures (about 1 min)
make all             # regenerate every table, figure and number from results/, then build paper/main.pdf
                     # (does NOT re-run the experiments; a few minutes)
```

* `make all` is deterministic: two runs give byte-identical CSVs, figures and macro lines (only the header line of
  `paper/numbers.tex`, which records the commit, can differ).
* The extended paper: `cd paper/extended && pdflatex main_ext && bibtex main_ext && pdflatex main_ext && pdflatex main_ext`.
* Re-running the experiments themselves takes about 2.8 days on 2 CPU cores:
  `bash experiments/RUN_SCORED.sh` (resumable; it skips finished jobs and refuses held-out jobs unless gate G2 is recorded
  as approved in `.lab/gates.json`).
* Simulator tests: `python3 -I -m pytest -q experiments/sim/tests`. Instrument checks: `python3 experiments/validate.py --quick`.
* Proof checks: `python3 -I theory/check_proof.py` (development seeds only, about 2 min).

Every number in the papers is a macro in `paper/numbers.tex`, and every macro line carries a `% src=` note saying which file
and computation produced it. Nothing is typed by hand.

## 6. How the study was run (and what changed)

1. **G0** question approved; **G1** protocol frozen and pushed before any scored run.
2. Development and validation on development days only; a pilot found the power-limited gap that led to condition C.
3. Evaluation stage (700 days), then a pre-registered analysis written blind and only then run on the results.
4. Reproducibility audit from a fresh clone (byte-identical rebuild, six jobs re-run from scratch), then **G2**.
5. One held-out confirmation run (700 new days, same policies), then the final analysis.

All deviations from the frozen protocol are dated at the end of `PROTOCOL.md` and indexed in `.lab/DEVIATIONS.md`. All but one
were made before any scored result was seen; the exception (17 Dec 2026) corrected a double count in Q2, relabelled an
exploratory classifier and added descriptive views; it changed no decision rule. Incidents (a dry run that touched three
evaluation-day jobs with throwaway policies, a stalled driver, a history rewrite that changed commit hashes but not content)
are recorded in `.lab/ALERTS.md` and `.lab/gates/PROVENANCE.md`.

## 7. Limitations (read before citing)

Synthetic PV and load for one site and one plant; simulation only; a naive persistence forecaster; the forecast-free comparator
is fully conservative (it is not the short-window rollout of Nekoei et al., which was not compared); the PPO policies did not
beat load following; robust MPC was time-limited and is exploratory; the proofs hold for the model and its stated assumptions
(A1-A7), not for real minigrids.

## 8. AI use

During the preparation of this work, the author used Claude (Anthropic) as a research assistant for literature search,
experiment and analysis code, statistical analysis, drafting of proofs and text, and editing. The author chose the topic and
approved the research question, approved the pre-registered protocol and every deviation, independently re-derived the propositions and verified the citations (`paper/AUTHOR_CHECKS.md`), and takes full responsibility for
the content.

## 9. Cite and licence

Paper (extended preprint): Aidoo, C. (2026). *A Closed-Form Reserve Certificate for Learned Minigrid Dispatch: Sound in Simulation,
Costly at Realistic Forecast Error* (extended version). engrXiv. https://doi.org/10.31224/9162 (not peer reviewed; a letter version is submitted to IEEE
Control Systems Letters).

Code and data, version 1.0.0: Aidoo, C. (2026). *A Closed-Form Reserve Certificate for Learned Minigrid Dispatch: Sound in
Simulation, Costly at Realistic Forecast Error: code and data* (1.0.0). Zenodo. https://doi.org/10.5281/zenodo.25422336

See also [`CITATION.cff`](CITATION.cff). Code: MIT ([`LICENSE`](LICENSE)). Paper text, figures and data: CC BY 4.0.
Contact: clement.aidoo@canlabs.org
