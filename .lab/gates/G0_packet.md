# G0 Question: Certified battery reserve for learned minigrid dispatch (working title)
Date: 2026-12-08   Paper class: note (IEEE L-CSS letter, 6 pages); standard only if real sub-hourly irradiance and a second site are added   Budget used: 4/35
Decision requested: **approve the REVISED question** below, reject it, or redirect. No external deadline (L-CSS and PES Letters take submissions year-round); proposed self-set submission target 2027-02-23.
Commit: see `git log` (packet committed as "P0: novelty, charter verdict and G0 packet")
Read these first: this file, `.lab/gates/G0_charter.md`, `.lab/gates/G0_novelty.md`, `.lab/gates/threat_check.md`, `.lab/gates/venue.md`.
Charter steward verdict: **APPROVE-FOR-HUMAN with conditions** (9 conditions, `.lab/gates/G0_charter.md`)
Authorship and AI use: Clement Aidoo is the sole (human) author; AI assistance is disclosed with the Charter AI-use statement in every version.
Licences: project code MIT, paper CC BY 4.0; pymgrid LGPL-3.0 (dependency only); SCU data CC BY-NC (not used, unreachable); Nair minigrid repo has no licence (not used).
Open alerts (verbatim from `.lab/ALERTS.md`):
- AMBER 2026-12-08 literature-scout near-neighbour nekoei2025shielded (arXiv:2512.01046): shielded RL on remote wind-battery-genset microgrid, guaranteed constraints, 24% fuel cut vs industry heuristic; narrows novelty to closed-form + solar + forecast-error sweep + unserved energy lit/landscape.md:52
- AMBER 2026-12-08 novelty-analyst new near-neighbour looney2026readiness (arXiv:2610.40078): necessary-and-sufficient battery readiness boundary under bounded PV/load error, infeasible regime and cost premium measured; narrows our delta to closed form + learned policy + start delay/undersized genset + fuel give-back curve .lab/gates/G0_novelty.md:58
- AMBER 2026-12-08 charter-steward Hussain, Bui, Kim 2018 n-interval battery cut (Eq. 13) "varies with forecast net load" and is benchmarked in arXiv:2610.40078 Table 2: closest published analogue of R*, still unopened; must be opened before G1, not G3 .lab/gates/G0_novelty.md:59

## Question
**Original** (verbatim from `.lab/QUESTION.md`). **You have not seen this wording before:** the Research Director drafted it from your choice of topic 4 of the August list ("offline safe RL for off-grid solar minigrids") on 2026-12-08. Please confirm it as a fair statement of your intent, separately from approving the revision:
> For an off-grid solar-battery-diesel minigrid, can a closed-form physics shield on battery state of charge, inverter power and generator limits let a learned dispatch policy reduce diesel fuel and unserved energy relative to a rule-based dispatcher while never violating those limits, including when solar and load forecasts are wrong?

**Revised (novelty analyst, recommended for approval; verbatim from `.lab/gates/G0_novelty.md`):**
> In a simulated off-grid PV-battery-diesel minigrid whose generator needs d steps to come online and whose net-load forecast error is bounded by ε per step, is a closed-form cumulative-deficit battery reserve R*(d, ε, κ) (a sequent-peak sum over the forecast window, no solver and no rollout, where κ is generator capacity over peak net load) both sufficient and necessary for a learned dispatch policy never to cause a supply shortfall that a generator-on-at-full-power fallback would have prevented, and how much of the policy's fuel saving over a HOMER-style load-following dispatcher does the certificate give back as ε grows, compared with a forecast-free worst-case rollout shield and a robust MPC that use the same bounds; it is refuted if any held-out episode whose errors stay inside ε shows an avoidable shortfall under the shield, if an adversarial error sequence inside ε fails to cause an avoidable shortfall when the reserve is lowered below R* by more than one step's energy, or if the closed-form shield gives back more fuel than the rollout shield beyond a margin pre-registered at G1.

- **Why the original cannot stand:** arXiv:2512.01046 (opened in full by the Director, `threat_check.md`) already shows shielded RL on a remote wind-battery-diesel microgrid with 24% less fuel than an industry heuristic and zero constraint violations. As received, the question would be STOP.
- **Expected answer:** the reserve is sound inside ε; tightness may fail once generator minimum load and battery efficiencies enter (a likely and publishable correction); the fuel give-back grows with ε and is largest when the generator is undersized (κ < 1).
- **Positive result means:** a learned dispatcher can be certified with a one-line reserve check, and better forecasts buy a measurable amount of fuel under certification.
- **Negative result means:** the guarantee itself costs most of the RL fuel saving at realistic forecast error, so uncertified or clipping-only RL fuel claims overstate deployable savings. Publishable either way.
- Refutation criteria are in the revised question and will be frozen in PROTOCOL.md at G1 (including the give-back margin and the definition of "avoidable shortfall" against the fallback).

## Novelty (G0_novelty.md): REVISE, scores new 3, matters 3, answerable 4, negative-result value 4, class 3
Closest prior work and the difference:
1. Nekoei et al. 2025 (arXiv:2512.01046): shielded SAC, wind + battery + 2 gensets, 9-minute digital-twin rollout shield under historical worst cases, forecasts unused. No PV, no inverter limit, generators sized above peak (no unavoidable-shortfall regime), no closed form, no tightness test, no fuel-cost-versus-bound curve.
2. Looney et al. 2026 (arXiv:2610.40078, opened by the Director): necessary-and-sufficient battery readiness boundary under bounded PV and load error, with a resource-limited regime and a measured cost premium. Offline DP with Gurobi, hourly, grid-connected military setting, no learned policy, explicitly no generator-start transients.
3. Eichelbeck et al. 2022 (arXiv:2205.06212): safe-set projection for RL dispatch with forecast lower bounds (reachability + QP). No diesel or fuel, no infeasible regime, not closed form.
What is NOT claimed as new: the reserve formula itself is the textbook sequent-peak (largest cumulative deficit) rule applied to the worst-case net load. The contribution is its use as an O(H) certificate on a learned policy, the adversarial tightness test, and the fuel give-back curve against a forecast-free rollout shield and robust MPC.
Not yet checked: Hussain, Bui and Kim 2018 (IEEE Access, robust n-interval battery reserve, Eq. 13), seen only as described in Looney et al. (Table 2, where it "varies with forecast net load"); it is the closest published analogue of R* and must be opened **before G1** (charter condition 1). If R* reduces to it, the reserve is claimed as reuse only and G0 is re-run.

## Venue (venue.md)
Plan of record: IEEE Control Systems Letters (6 pages incl. references, rolling submission, no APC on the non-open-access route, prescreen judges novelty). Backup: IEEE PES Letters (3 pages, USD 250 for a 4th). Stretch: IEEE Transactions on Smart Grid only if the study grows. Go/no-go at G2 (target 2027-01-26). Venue pages were read from cached copies dated 2026-10-03 to 2026-12-07; re-check live before G3.

## Class, budget and resources
- Class: note (6-page letter). Budget: 3 of 35 instances used (scoping); expected total 12-18.
- Compute: this cloud workspace only (2 vCPU, 7 GB RAM). Author's laptop not needed. MEASURED: pvlib 0.16.1 and pymgrid 1.2.2 installed; torch and stable-baselines3 not yet installed (pip reachable).
- Data: primary 5-minute synthetic PV (pvlib clear-sky at a stated tropical coordinate times a Markov clear-sky index) and a synthetic village load, both labelled synthetic; secondary pymgrid hourly US TMY3 PV and DOE reference loads. NASA POWER, PVGIS, Zenodo and Hugging Face are unreachable from the shell. Optional upgrade: the author downloads a real Ghana irradiance file in a browser.
- Simulator: own numpy single-bus model, cross-checked against pymgrid on the hourly setting.

## Validation level and risks
- Validation: simulation only, with an adversarial tightness test that does not depend on policy quality, a held-out day set closed until G2, and robust MPC as a certified-optimum reference.
- Feasibility: RL training on 2 vCPU is plausible for small MLP policies (not yet benchmarked). Robust MPC needs an LP solver (scipy linprog or HiGHS).
- Claims: the premise that undersized generators are common in sub-Saharan minigrids is UNVERIFIED and stays out of the paper unless sourced.
- Licences: pymgrid is LGPL-3.0 (use as a dependency, do not copy data into the repo without checking its licence). No dual-use or ethics concerns.
- Schedule: about 2-3 weeks of agent time to G3 if RL training cost is as expected.

## Decisions for the author
0. Confirm or edit the original wording (drafted for you, see above). Note the drift: your August topic said "offline" safe RL (learning from logged data only); neither question uses offline RL. Say if "offline" was meant as "off-grid" (assumed) or as offline RL.
1. Approve, edit or reject the revised question.
2. Accept class "note" (6-page L-CSS letter) with an upgrade path, or ask for "standard" now.
3. Synthetic 5-minute data as primary, or download a real Ghana irradiance file yourself.

## Commands
- Approve: `/canlabs-research-os:lab-gate approve G0 <your conditions, e.g. the 9 charter conditions>`
- Reject: `/canlabs-research-os:lab-gate reject G0 <reason>`
