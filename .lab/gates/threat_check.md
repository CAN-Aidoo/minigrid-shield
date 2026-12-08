# Most threatening paper, opened by the Research Director (2026-12-08)
nekoei2025shielded, arXiv:2512.01046v1 (30 Nov 2025), "Shielded Controller Units for RL with Operational Constraints Applied to Remote Microgrids" (Mila, Hydro-Quebec IREQ). Full text pages 1-8, 10 read via alphaXiv.

What it does (MEASURED, quotes from the PDF):
- Remote microgrid: one wind turbine, one battery (600 kW, 672 kWh, SoC 10-90%), two gensets (440 kW, start/cool-down routines, 30-min min runtime, ISO 8528-1 48-h average cap). Real one-year demand and wind data; industry forecasts 7.5 h ahead.
- Hierarchical white-box shields (SCUs), each with a digital twin. Battery shield clips setpoints to SoC limits; microgrid shield enforces zero balance ("A negative balance, or shortage, is a critical failure").
- Recovery shield = model predictive shielding: 9-minute digital-twin rollout under two scenarios, worst case uses historical extreme levels and fastest historical rates of change; "The recovery shield guarantee should hold irrespective of the precision of exogenous variable predictions, so they are not used here."
- SAC + LSTM, 10 seeds; "24% reduction in fuel consumption without increasing battery degradation" vs a heuristic; no constraint violated; ablation without recovery shield shows shortages.
- Code and data public (github.com/chandar-lab/SCU_RL_MicroGrid).

What it does NOT do:
- No solar PV (wind only); no inverter power limit; gensets sized above peak demand (2 x 440 kW vs max demand 540 kW), so shortage is always avoidable and there is no infeasible regime.
- Guarantee is by simulated rollout under historical worst-case bounds, not a closed-form condition; no statement of when a safe action exists.
- No sweep of forecast-error or ramp bound against fuel cost: the price of the guarantee as the bound widens is not measured. Forecasts are not used by the shield at all.
- No unserved-energy accounting for undersized systems (typical of sub-Saharan minigrids); no MPC baseline.

Consequence: the original question ("can a shield let a learned policy cut fuel vs a rule-based dispatcher while never violating limits") is ANSWERED YES by this paper for wind-battery-diesel. Our contribution must move to what it leaves open.
