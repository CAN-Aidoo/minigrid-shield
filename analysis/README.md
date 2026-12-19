# analysis/

Turns `results/` into every number, table and figure in the papers. Nothing here runs a simulation.

| File | What it does |
|---|---|
| `analyse.py` | applies the frozen decision rules of `PROTOCOL.md` (Q1-Q5 and all deviations) -> `out/*.csv`, `RESULTS.md`, `../paper/numbers.tex` |
| `figures.py` | all figures -> `out/fig/*.pdf` |
| `labnum.py` | writes `numbers.tex`; every macro carries `% src=` provenance |
| `POWER.md`, `power.py` | power analysis, the independent statistician's review, sizing of the day count, countersigns |
| `design_calibration.json` | the frozen eps levels and forecast-free bounds (calibration days only) |
| `tests/` | analysis tests on synthetic fixtures with planted effects |

Run: `make analysis figures` (deterministic). `RESULTS.md` is the one-page summary of every decision.
