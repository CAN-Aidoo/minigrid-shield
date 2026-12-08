# G0 addendum: charter condition 1, Hussain, Bui and Kim 2018 versus R* (Research Director, 2026-12-08)
Source: A. Hussain, V.-H. Bui, H.-M. Kim, "A Proactive and Survivability-Constrained Operation Strategy for Enhancing Resilience of
Microgrids Using Energy Storage System," IEEE Access 6:75495-75507, 2018, doi:10.1109/ACCESS.2018.2883418. Full PDF supplied by the
author (uploaded 2026-12-08), opened with pdftotext; equations (12)-(16) read on pp. 75499-75500.

## What Eq. (12)-(13) is (MEASURED from the PDF)
- Eq. (12): net critical load NL_{x,t} = 0 if the critical load is below renewable output, otherwise P_cl - P_r (forecast values).
- Eq. (13): SoC^res_{n,x,t} >= SoC_min + (100/P_cap) * sum_{tau=t}^{t+n} NL_{x,tau} (truncated at the horizon end T).
- Quote: "These resiliency cuts can assure the survivability of critical loads for n intervals after the occurrence of an event."
- Setting: grid-connected hybrid AC/DC microgrid; "the scheduling horizon is 24 hours (one day) with a time step of 1 hour".
- Uncertainty: loads and renewables are handled by a two-step adaptive robust optimisation of the dispatch (budgeted polyhedron,
  Eq. 16-19), NOT inside the cut; the cut uses nominal values. Generators (CDGs) are not credited in the cut: the battery alone
  carries the net critical load for n intervals. n is chosen by an iterative feasibility index (RCI, Eq. 14-15), not derived.

## Comparison with R*(d, eps, kappa)
| Feature | Hussain Eq. (13) | R* (approved question) |
|---|---|---|
| Form | closed-form sum over a fixed n intervals | closed-form largest cumulative deficit (sequent-peak) over the forecast window |
| Generator | not credited | credited at capacity after start-up delay d (kappa = capacity / peak net load) |
| Forecast error | not in the cut (handled by robust dispatch) | worst case inside +/- eps per step is in the cut |
| Window | n chosen by trial (RCI) | derived from d and the deficit profile; no free parameter |
| Efficiency / inverter limit | SoC in % of capacity, no efficiency, no power limit | discharge efficiency and inverter power limit enter |
| Controller certified | MILP dispatch (optimisation) | learned policy (shield) |
| Tightness / necessity | not claimed or tested | tested adversarially (refutation clause 2) |
| Resolution | 1 h | 5 min primary |

## Verdict
R* does NOT reduce to Hussain's cut in general. Hussain's Eq. (13) is the special case kappa = 0 (no generator credit), eps = 0
(nominal forecast), window n = d, unit efficiency: then net deficit is non-negative, so the largest cumulative deficit equals the plain
n-interval sum, which is exactly Eq. (13). With a generator credited after d, the per-step deficit can turn negative and the maximum
over partial sums is what binds; with eps > 0 the worst case enters the cut.
Consequence for claims (binding on the paper): R* is presented as a straightforward generalisation of the Hussain n-interval cut (and
of the textbook sequent-peak rule), NOT as a new formula. The contributions remain: (i) its use as an O(H) certificate on a learned
dispatch policy, (ii) the adversarial necessity (tightness) test, (iii) the fuel give-back curve versus eps against a forecast-free
rollout shield and robust MPC, including the undersized-generator regime. Scope holds; G0 re-run is NOT triggered (G0_novelty.md
re-run trigger "the Hussain 2018 text matches R*" is not met).
Follow-up for the literature-scout (charter condition 3): add hussain2018proactive to lit/sources.csv and paper/refs.bib with a quote.
