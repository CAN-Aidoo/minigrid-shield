# Author checks before submission (Clement Aidoo)

Do these yourself. When both are done, the AI-use statement may say that you "independently re-derived the propositions and verified
the citations against their sources". Tick each box and date it; commit this file when done.

## A. Re-derive the two propositions (about 1.5-2 h)
Read `paper/main.tex` Sec. III-B/III-C first, then work on paper without looking at `theory/proof.md` until each step is done.
- [x] A1. Write the battery energy update for one step (charge/discharge efficiency, inverter limit) from `experiments/sim/plant.py`.
- [x] A2. Define the worst-case net load u_t = forecast_t + eps and the fallback F (generator on now, full power after d steps,
      battery at max discharge within the inverter limit, PV uncurtailed).
- [x] A3. Derive R* as the largest cumulative deficit of F over the window (backward recursion). Check by hand on a 4-step example
      that it equals Hussain's Eq. (13) when kappa = 0, eps = 0, unit efficiency.
- [x] A4. Show: if SoC_t >= R*_t and the true net load stays <= u, then running F from t never runs the battery empty
      (only power-limited shortfall remains). This is the core of Proposition 1.
- [x] A5. Show why C is needed: find a step where net load > inverter limit before the generator is on; check C forces the start.
- [x] A6. Induction: the shield admits an action only if the next state keeps SoC >= R* and C holds; otherwise it applies exactly F.
      Conclude: no avoidable shortfall (Proposition 1), up to the stated numerical tolerance and assumption A7.
- [x] A7. Minimality (Proposition 2): start F at R* - delta under net load = u; show the extra shortfall is at least eta_d * delta.
- [x] A8. Now compare with `theory/proof.md` and `theory/REVIEW.md`; note any step where you disagree in a line below.
Notes / disagreements: None

## B. Verify the citations (about 1 h)
Use `audit/citations.csv` (one row per citation). For each row, open the source yourself and confirm the quote supports the sentence.
- [x] B1. Nekoei et al. 2025 (arXiv:2512.01046): wind (no PV), 9-minute rollout shield, forecasts unused, 24% fuel cut, 600 kW battery limit.
- [x] B2. Looney et al. 2026 (arXiv:2610.40078): viability kernel, "if and only if" (exact boundary), computed boundary conservative, hourly.
- [x] B3. Hussain, Bui, Kim 2018 (your PDF): Eq. (12)-(13), the n-interval sum, no generator credit.
- [x] B4. Klemes 1979: sequent-peak / mass-curve storage rule.
- [x] B5. HOMER load-following sentence: the cited pages support the exact wording in the Introduction.
- [x] B6. PPO, Stable-Baselines3, HiGHS, pvlib: each cited where the tool is used.
- [x] B7. Every other row in `audit/citations.csv` marked SUPPORTED by you.

Signed off: Clement Aidoo, 2026-12-19
