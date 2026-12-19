# Literature landscape: closed-form physics shield for learned dispatch on an off-grid solar-battery-diesel minigrid

Question (verbatim, `.lab/QUESTION.md`): "For an off-grid solar-battery-diesel minigrid, can a closed-form physics shield on battery state of charge, inverter power and generator limits let a learned dispatch policy reduce diesel fuel and unserved energy relative to a rule-based dispatcher while never violating those limits, including when solar and load forecasts are wrong?"

Scout: literature-scout, 2026-12-08. Evidence labels: SOURCED = quote in `lit/sources.csv` from a page opened this task; MEASURED = shell command run this task; INFERENCE = my reading, not a source claim; UNVERIFIED = not checked. `opened=full` means the full text was retrieved and the cited sections read (for long papers I searched the saved text by keyword rather than reading every line).

## Closest works

**1. Nekoei et al., Shielded Controller Units (SCU), `nekoei2025shielded`.**
- What it does: white-box shield hierarchy ("SCUs") around an SAC agent that dispatches a remote microgrid. SOURCED: "achieves a 24% reduction in fuel consumption without increasing battery degradation, outperforming other baselines while satisfying all constraints". One baseline is an "industry heuristics" policy "currently deployed in industrial settings" (read in the text, near the Figure 3 discussion). A "recovery shield" keeps the generation/load balance feasible and, in the text I read, "should hold irrespective of the precision of exogenous variable predictions, so they are not used here".
- Setting: one wind turbine, one battery, two fuel gensets, real-world demand and wind data (per the repo README), forecasts at 15-minute intervals. Code is on GitHub (MIT); data licence CC BY-NC 4.0 (MEASURED from the cloned repo).
- Does NOT do (from my reading and keyword search of the full text): no solar PV; no inverter power limit (the word "inverter" does not occur); no unserved-energy metric (it counts "negative balance" violations); no forecast-error sweep (guarantee is argued by worst-case scenario simulation, not tested against degraded forecasts); the shield is built from digital-twin rollouts over 8 steps, not a closed-form expression; no sub-Saharan or tropical data.

**2. Liu et al., approximate EMPC by imitation learning, `liu2025approximate`.**
- What it does: a neural network imitates a mixed-integer economic MPC for a microgrid with fuel generators, renewables, one storage unit and curtailable loads. SOURCED: "a constraint-tightening approach combined with a projection layer is proposed to ensure recursive feasibility and constraint satisfaction of the learned controller". Forecast uncertainty in renewables and load is built into the constraint tightening, and recursive feasibility is proved (Theorem 1).
- Setting: grid-connected microgrid model (the paper says "grid-connected"), simulation.
- Does NOT do: not reinforcement learning (imitation of an MPC expert); no rule-based dispatcher baseline (it compares to the expert EMPC and to a baseline imitation network); no off-grid/islanded case; the projection set comes from MPC tightening, not a closed-form physics expression; no unserved-energy-versus-diesel trade-off against HOMER-style rules.

**3. Eichelbeck et al., `eichelbeck2022contingency` and CommonPower `eichelbeck2024commonpower`.**
- What they do: 2022 paper SOURCED: "we propose a formally validated RL controller for economic dispatch", with an islanding-contingency constraint from set-based backwards reachability and a QP projection layer; the conclusion states the controller "never violates constraints" in a residential case study. CommonPower (pip, MIT) adds automatic safeguards: "The built-in implementation is based on a robust optimal control formulation of the system constraints and considers model uncertainties as well as disturbances", plus a built-in robust MPC.
- Setting: household PV plus two batteries and a grid connection (2022); campus and building microgrids (CommonPower). Forecasts in the 2022 case study are real data plus bounded noise.
- Do NOT do (keyword search of the full text of CommonPower returned zero hits for diesel, genset, fuel, unserved, islanded, off-grid, closed-form): no diesel generator or fuel metric; no unserved-energy metric; the shield is a solved optimisation (QP or robust OCP), not closed-form; no rule-based HOMER-style baseline.

**4. Guo et al., AutoGrid AI, `guo2025autogrid`.**
- What it does: PPO with transformer forecasts for remote-community microgrids, compared with a rule-based algorithm and a MILP look-ahead. SOURCED: "significant improvements in both energy efficiency and operational resilience when compared to traditional rule-based methods".
- Setting: three microgrids (US, Norway, synthetic Quebec), grid-connected, hourly or 5-minute data.
- Does NOT do: no safety layer or guarantee (the rule-based baseline "always makes sure that all load is met", the RL agent is only penalised in reward); no diesel in two of three cases (a generator appears only in the Mesa del Sol case, no fuel metric reported); no forecast-error stress test.

**5. Huo et al., physics-inspired safe RL for buildings, `huo2024physics`.**
- What it does: derives a steady-state feasible region from physics and projects the DQN action onto it. SOURCED: "The proposed approach can achieve strict constraint guarantees based on prior knowledge of a set of developed hard steady-state rules."
- Setting: building HVAC with PV and storage, one sunny day, 15-minute steps.
- Does NOT do: the safe layer covers room temperature only (storage limits enter as reward penalties in the paper's reward, equations 14-15); the authors state precise control "is only obtained as a result of the exact RC model parameters", so model mismatch is untested; no diesel, no off-grid, no unserved energy.

**6. Nair, sub-Saharan islanded microgrid design and dispatch, `nair2026multiobjective`.**
- What it does (setting and baseline source): sizes a PV-battery-diesel microgrid for Timbila, Kenya with an hourly simulation whose dispatch is the rule-based load-following table. SOURCED: "it follows the load-following logic of most deployed off-grid controllers and of HOMER Pro’s default strategy". Reports unmet load (DPSP) and a 12.2 kW generator for the all-load design.
- Does NOT do: no learned policy, no shield. Useful as the rule-based comparator definition (Table 2 steps 1-7) and as a public repository (see Datasets).

**7. Looney, Weathers and Judson, readiness-constrained pre-islanding dispatch, `looney2026readiness` (added 2026-12-08, AMBER).**
- What it does: SOURCED: "A state is viable if and only if its battery energy meets or exceeds the readiness boundary". A robust viability kernel (budgeted PV and load error, Bertsimas-Sim sets) is computed offline by dynamic programming and stored as a time-varying battery-energy boundary that constrains grid-connected dispatch. It has a resource-limited regime (boundary = +infinity) and a measured cost premium ($383.92, 0.30% per week) versus economic-only dispatch, and it benchmarks fixed reserves and Hussain's n-interval cut (Table 2). The computed boundary is only conservative (Proposition 2, eq. 14b), not shown necessary.
- Setting: military microgrid, grid-connected dispatch preserving 14-day islanding; 12 MW PV, 16 MWh battery, 13 x 0.8 MW emergency diesel generators, fuel inventory; hourly; synthetic load, PVWatts TMY, PJM prices; Apple M4 with Gurobi, 53.3 h offline.
- Does NOT do: no learned policy; not closed form (offline DP plus solver); no sub-hourly detail (SOURCED: "Hourly resolution does not represent subhourly frequency, voltage, or generator-start transients."); objective is endurance, not diesel fuel saving against a rule-based dispatcher; no unserved-energy-versus-fuel comparison for an off-grid system.

**8. Hussain, Bui and Kim, resiliency cuts, `hussain2018proactive` (added 2026-12-08, AMBER).**
- What it does: SOURCED: "These resiliency cuts can assure the survivability of critical loads for n intervals after the occurrence of an event." Eq. (13) requires battery SoC >= SoC_min + (100/P_cap) x the sum of forecast net critical load over n intervals (Eq. 12 defines net critical load as zero when renewables cover the critical load). Uncertainty is handled by a two-step adaptive robust optimisation of the dispatch, not inside the cut. Full text read (author-supplied PDF), equations on pp. 75499-75500; see `.lab/gates/G0_addendum_hussain.md`.
- Setting: grid-connected hybrid AC/DC microgrid, 24 h horizon, 1 h steps, MILP dispatch.
- Does NOT do: generators are not credited in the cut (battery alone carries the net load); no forecast error in the cut; n is chosen by trial via a feasibility index, not derived; SoC in percent with no efficiency or inverter power limit; no learned policy; no tightness test. Our reserve R*(d, eps, kappa) reduces to Eq. (13) only in the special case kappa = 0, eps = 0, window n = d, unit efficiency (INFERENCE, from the Director's addendum); it must be presented as a generalisation of this cut and of the sequent-peak rule (`parasolpy2026sequentpeak`, `ren2023storage`), not as a new formula.

## Gap

What the opened set already does (do not claim these as new): hard-constraint shields or projections on RL dispatch for microgrids (`nekoei2025shielded`, `eichelbeck2022contingency`, `eichelbeck2024commonpower`); guarantees that argue robustness to forecast error by worst-case sets or constraint tightening (`nekoei2025shielded`, `liu2025approximate`, `eichelbeck2024commonpower`); fuel reduction against a deployed heuristic (`nekoei2025shielded`); RL beating rule-based dispatch without guarantees (`guo2025autogrid`).

What the opened set does not contain (the narrow gap the question exploits, INFERENCE from the absence of these in 30 opened rows, not proof of absence):
1. A closed-form (analytic, no solver, no rollout) shield expressed jointly on battery SoC (with SoC-dependent power limits, cf. `gomez2025soc`), inverter power and generator minimum/maximum output for a PV-battery-diesel system.
2. A study that reports diesel fuel and unserved energy together, relative to a HOMER-style load-following or cycle-charging dispatcher (`homer2026dispatch`, `nair2026multiobjective`), for a solar-driven system. `nekoei2025shielded` is wind-driven and reports fuel and battery degradation, not unserved energy.
3. An explicit sweep of solar and load forecast error (bias, noise, outage of the forecast) that shows the guarantee does not depend on forecast quality while reporting the cost of that guarantee.
4. Open, reproducible data from a sub-Saharan or Ghana site; the closest are `nair2026multiobjective` (Kenya, repo without a licence file) and pymgrid (US data).

Caution for the claim (INFERENCE): "never violating those limits" is satisfied by any clipping shield, so the scientific content is the trade-off. A shield on SoC, inverter and generator limits cannot create energy; under a forecast miss the shield can keep every limit and still shed load. The paper should therefore state the guarantee as "limits are never violated" and report unserved energy as an outcome, not as guaranteed zero. `nekoei2025shielded` already handles the balance constraint with a recovery shield, so the novelty must rest on points 1 to 4, not on "first shield for microgrid RL".

## Threats to novelty

**Most threatening: `nekoei2025shielded` (Nekoei et al., arXiv:2512.01046, Mila / Hydro-Quebec). AMBER.** It is the only opened paper that combines a hard-guarantee shield, a learned (RL) dispatcher, fuel generators plus battery in an off-grid setting, a fuel-reduction headline against a deployed heuristic, and open code. What it does: see Closest works 1. What it does not do: solar, inverter limit, closed form, unserved-energy metric, forecast-error sweep, Africa. A reviewer will ask why our shield is not "SCU with PV". The answer has to be the closed form (computational cost and analysability), the forecast-error experiment, and the unserved-energy/fuel Pareto.

**Added 2026-12-08 (charter condition 3), two near neighbours of the revised question (reserve certificate on a learned dispatcher):**
- `looney2026readiness` (AMBER): owns "necessary-and-sufficient-style battery-energy reserve under bounded PV and load error, with an infeasible regime and a measured cost premium". Delta to state in the paper: closed form with no solver, a learned policy, generator start delay and an undersized generator, sub-hourly steps, and fuel give-back versus a rule dispatcher and a forecast-free rollout shield.
- `hussain2018proactive` (AMBER): the n-interval SoC cut is the published special case of R* (see Closest works 8). Claim R* as generalisation and reuse. Re-run of G0 is not triggered because R* does not reduce to Eq. (13) in general.
- Textbook status of the reserve: `klemes1979storage` (Water Resources Research, peer-reviewed; sequent peak as an inverted Rippl mass-curve method) is the primary source for the largest-cumulative-deficit rule; `parasolpy2026sequentpeak` and `ren2023storage` are secondary (documentation page, news item) and should not be the cited basis; the paper must not present the sum itself as new.

Ranked list:
1. `nekoei2025shielded`: as above.
2. `liu2025approximate` (AMBER): learned controller with forecast-uncertainty constraint tightening, projection layer and a proved recursive-feasibility guarantee for a fuel-generator microgrid. It already owns the "guarantee under wrong forecasts" claim for imitation-learned controllers. Not RL, grid-connected, no rule-based baseline, no closed form.
3. `eichelbeck2022contingency` and `eichelbeck2024commonpower`: formally validated RL dispatch and an installable framework with robust safeguards and robust MPC. Own the "provable safe RL for microgrid dispatch" framing; no diesel, no unserved energy, optimisation-based shield.
4. `ceusters2023adaptive` (abstract only) and its real-world validation `ruddick2024realworld` (full): safety layer with hard constraints on hardware, where "Simple rules, machine learning and optimization based methods obtained equal costs" (SOURCED, home energy system, not a minigrid). A warning that a learned policy may not beat a good rule on cost.
5. `huo2024physics`, `malik2026hierarchical`, `nguyen2023drsf`, `markgraf2026projection`: shields and projections in neighbouring power-system settings; these set the vocabulary and the "action aliasing" caveat (`markgraf2026projection`), not the claim.

No source in the opened set already answers the question as asked, so I raised no RED alert. One AMBER line was appended to `.lab/ALERTS.md` for `nekoei2025shielded`.

## Datasets and environments (reachability MEASURED from this workspace shell, 2026-12-08)

| Item | Result |
|---|---|
| pymgrid 1.2.2 (`henri2020pymgrid`) | on PyPI (`pip index versions`, sdist downloaded); GitHub `Total-RD/pymgrid` reachable; licence GNU LGPL 3.0 (PKG-INFO); sdist ships 14 CSVs incl. PV and load time series (US TMY3 cities); PV + battery + genset microgrids; ships rule-based and MPC controllers. Best fit; data are US, not Ghana |
| gym-anm 2.0.1 (`henry2021gymanm`) | PyPI and GitHub reachable; MIT; no data files in the wheel; distribution-network tasks, not a minigrid |
| CityLearn 3.9.3 (`nweye2024citylearn`) | PyPI and GitHub reachable; MIT; the wheel contains no CSV or JSON (so datasets are fetched elsewhere at run time: UNVERIFIED where); buildings, not off-grid |
| CommonPower 0.5.1 (`eichelbeck2024commonpower`) | PyPI and GitHub (`TUMcps/commonpower`) reachable; MIT; no data files in the wheel; no diesel component found in the paper text |
| PowerGridworld (`biagioni2021powergridworld`) | GitHub `NREL/PowerGridworld` reachable; NOT on PyPI (`pip` found no distribution) |
| SCU code (`nekoei2025shielded`) | GitHub `chandar-lab/SCU_RL_MicroGrid` cloned; code MIT; data licence CC BY-NC 4.0 (non-commercial); the data live on Hugging Face (`chandar-lab/remote_microgrid_data`), which returned no HTTP response from this shell, so the data are NOT reachable here |
| Nair repo (`nair2026multiobjective`) | GitHub `vineetjnair9/microgrid_optimization` cloned (76 MB); `revision_ASOC/README.md` says `data/` holds "NASA POWER data for the site"; MATLAB code; no LICENSE file found within 3 directory levels, so reuse rights are unclear |
| Hosts with no HTTP response from the shell | NASA POWER API, PVGIS, Open-Meteo, Zenodo API, OpenEI, Hugging Face. `raw.githubusercontent.com` returned 200. `export.arxiv.org` was refused by the proxy (HTTP 403) |

Implication (INFERENCE): the only open solar and load series I confirmed reachable and usable offline are the pymgrid TMY3 files (LGPL) and the data inside the Nair repo (licence unclear). A Ghana-specific irradiance series would have to be downloaded by the author, or synthesised from a documented clear-sky model plus noise, and labelled as such.

## Not reached

- Added 2026-12-19: `klemes1979storage`, `raffin2021stable`, `huangfu2018parallelizing` and `holmgren2018pvlib` were read through fetch-tool excerpts or abstract pages, not full text. The pvlib JOSS page gave no summary sentence, so its quote is the opening fragment of the Summary from the JOSS PDF. The HiGHS row cites the article the HiGHS README asks users to cite; the article abstract does not mention HiGHS by name. Thomas and Burden / Fiering sequent-peak originals were not opened. `schulman2017proximal` was read in full via alphaXiv.

- Added 2026-12-08: the paper behind `ren2023storage` (ScienceDirect pii S2352152X23011325, journal not named on the news page) was not opened; only the Oxford news item was. `barley1995optimal` and `parasolpy2026sequentpeak` were read through a fetch tool (summary or stored copy), not as full text; the Barley quote is a fragment. Khodaei resiliency-oriented scheduling and OSTI 1857724 (BESS as operating reserve) were seen only as summaries and are not in sources.csv.

- Full text of the CANLABS P5 (doi:10.31224/8603, https://engrxiv.org/preprint/view/8603/version/11049) and P7 (doi:10.31224/8685, https://engrxiv.org/preprint/view/8685): only the landing-page abstract fragments were read; `doi.org` fetch for 8685 was blocked by the fetch tool, and I reached it through the engrXiv URL.
- Constrained-RL microgrid dispatch with reported violation counts (CPO / PPO-Lagrangian style): only `nguyen2023drsf` reports numbers (about 1000 mean training violations for SAC and CSAC versus 5.3 with the filter, in distribution-grid Volt/VAr control). Seen as search snippets only, not opened: https://arxiv.org/abs/2610.33654 (physics-informed safe RL, community batteries), https://arxiv.org/abs/2610.25151 (distributionally robust chance-constrained RL, home energy), https://arxiv.org/abs/2608.03149 (process-knowledge-embedded safe DRL, industrial microgrids).
- Safe RL with a safety layer in multi-energy systems, snippet only: https://arxiv.org/abs/2207.03830. Provably safe RL survey, snippet only: https://arxiv.org/abs/2205.06750.
- Decision-focused battery scheduling under load and PV uncertainty (microgrids), snippet only: https://arxiv.org/abs/2610.14782.
- Ghana quantitative evidence on diesel use, reliability or unserved energy in mini-grids: not obtained. The Ghana rows are a 2017 blog (`chikkatur2017ghana`, context only) and a thesis landing page (`gyan2022ghana`, thesis PDF not read). Candidate sources to open next: https://snv.org/assets/explore/download/viability_analysis_of_mini-grid_based_electrification_in_ghana_compressed.pdf and https://pmc.ncbi.nlm.nih.gov/articles/PMC10245072 (both seen only in a search result list).
- Residual RL in energy systems specifically: none found; `silver2018residual` is a robotics source.
- Dalal and Achiam abstracts were read through a fetch tool that returned only short quoted fragments, so those two quotes are fragments and the full abstracts were not seen verbatim.
- Hosts blocked from the shell: see the table above.
- Query not run: the negation angle ("shield does not improve cost" / "projection hurts performance") was not searched as a separate query; `markgraf2026projection` (action aliasing) and `ruddick2024realworld` ("equal costs") cover it only indirectly.

## Search log

All dates 2026-12-08. Route A = alphaXiv `discover_papers`; hits screened = titles and snippets in the returned list. Opened = alphaXiv `get_paper_content` (fullText) or `answer_pdf_queries`, or `WebFetch`.

| # | Query (angle) | Route | Hits screened |
|---|---|---|---|
| 1 | safe RL for off-grid / islanded microgrid energy management with diesel generator and battery (1) | A | 15 |
| 2 | safety layer / action projection / shield for RL in power systems, battery SoC (2) | A | 15 |
| 3 | benchmarks: pymgrid, CityLearn, Gym-ANM, PowerGridworld, microgrid benchmark (7) | A | 14 |
| 4 | model-based safeguarding / action projection under forecast uncertainty, Eichelbeck / Althoff (2, 5) | A | 14 |
| 5 | constrained MDP / Lagrangian safe RL for microgrid dispatch, violation results (3) | A | 16 |
| 6 | robust or stochastic MPC for off-grid PV-battery-diesel microgrid with forecast error (5) | A | 15 |
| 7 | residual RL on model-based or rule-based controllers in energy systems (6) | A | 15 |
| 8 | off-grid solar minigrids in sub-Saharan Africa: diesel, reliability, unserved energy (8) | A | 14 |
| 9 | control barrier function / safe filter for learned battery control (2) | A | 15 |
| 10 | Dalal safety layer, Achiam CPO, PPO-Lagrangian (3) | A | 15 |
| 11 | deep RL islanded PV-battery-diesel microgrid with hard-constraint guarantee, unserved load, 2024 onwards (1) | A | 15 |
| 12 | robustness of RL dispatch to solar and load forecast error, off-grid microgrids, mid-2024 onwards (5) | A | 15 |
| 13 | Ghana / West Africa solar-diesel mini-grid performance, diesel use, outages (8) | A | 14 |
| 14 | Eichelbeck 2022 provable safe RL dispatch, pre-2024 (2) | A | 13 |
| 15 | "HOMER load following cycle charging dispatch strategy generator battery" (4) | WebSearch | 9 |
| 16 | "Ghana mini-grid solar diesel hybrid off-grid communities island reliability diesel fuel study" (8) | WebSearch | 10 |
| 17 | CANLABS DOIs 10.31224/8603 and 10.31224/8685 | WebFetch (doi.org redirect; engrxiv.org pages) | 2 |
| 18 | citation chasing from `nekoei2025shielded` and `eichelbeck2024commonpower` related-work sections (Eichelbeck 2022, Ceusters 2023, Lambert and Hassani, factored shielding) | read in opened text, then A query 14 and WebFetch of arXiv abstract pages | 6 |
| 19 | WebFetch abstract pages: 1801.08757, 1705.10528, 2405.03848, 2407.00304, 2407.15865, 2501.12288, 2609.23590, 2304.08897; HOMER KB; World Bank blog; Nottingham repository | WebFetch | 12 |
| 20 | reachability: `pip index versions` and `pip download` for pymgrid, citylearn, gym-anm, commonpower, powergridworld; `git ls-remote` and `git clone --depth 1` of 8 GitHub repos; `curl` of 6 data hosts | Bash | 19 |
| 21 | (charter condition 3, 2026-12-08) re-open arXiv:2610.40078; WebFetch parasolpy reservoir guide, Oxford e-Research Centre news item, NREL/TP-441-7806 (WebSearch to locate the last two); pdftotext of author-supplied Hussain 2018 PDF | alphaXiv answer_pdf_queries, WebFetch, WebSearch x2, Bash | 6 |

Stopping rule: queries 11 to 14 added no new `threat` beyond rows already recorded (SCU, Liu, Eichelbeck recurred), so I stopped angle 1 and 2 searches.
