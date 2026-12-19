# Preprint submission (arXiv or TechRxiv), extended version

Upload package: `release/arxiv/minigrid-shield-extended-arxiv.tar.gz` (flat; compiles with pdflatex alone; includes `main_ext.bbl`).
The PDF carries the IEEE notice on page 1: "This work has been submitted to the IEEE for possible publication. Copyright may be
transferred without notice, after which this version may no longer be accessible."

- **Title:** A Closed-Form Reserve Certificate for Learned Minigrid Dispatch: Sound in Simulation, Costly at Realistic Forecast Error
- **Authors and affiliation:** Clement Aidoo, CANLABS, Accra, Ghana (ORCID 0009-0005-6893-2677; clement.aidoo@canlabs.org)
- **Licence:** CC BY 4.0
- **arXiv primary category:** eess.SY (Systems and Control); **cross-list:** cs.LG. (TechRxiv: choose the closest IEEE subject areas, e.g. Power and Energy / Control Systems.)
- **arXiv comments field:** 16 pages; extended version of a letter submitted to IEEE Control Systems Letters; code and data: https://github.com/CAN-Aidoo/minigrid-shield
- **Keywords:** safe reinforcement learning; shielding; microgrids; energy storage; diesel generator; forecast uncertainty; pre-registration
- **Funding:** none. **Conflicts of interest:** none.
- **Data and code availability:** https://github.com/CAN-Aidoo/minigrid-shield ; archived as version 1.0.0 at https://doi.org/10.5281/zenodo.25422336.
- **Preregistration:** https://github.com/CAN-Aidoo/minigrid-shield/blob/1069edc/PROTOCOL.md
- **AI disclosure:** as in the paper's Acknowledgment (Claude, Anthropic, used as a research assistant; the author takes full responsibility).
- **Validation level:** simulation only, synthetic PV and load data.

## Abstract (plain text, 1830 characters; arXiv limit 1,920; numbers identical to the PDF)
A learned dispatcher for an off-grid PV-battery-diesel minigrid can shed load that full generation would have served if it lets the battery run low while the generator is still starting. We study a solver-free certificate for such policies: a cumulative-deficit battery reserve R*, a direct generalisation of a published n-interval reserve cut and of the classical sequent-peak storage rule, paired with a commitment condition C that covers inverter-power-limited deficits during the generator's start delay. Both are closed-form checks, linear in the window length and in the start delay. We prove, in the discrete-time simulation model, that the shielded controller never causes an avoidable shortfall beyond a numerical tolerance when the net-load forecast error stays inside its bound and the window covers the episode, and that R* is minimal with respect to a generator-on fallback. We then test the certificate under a protocol frozen before any scored run, in synthetic simulation only, on an evaluation stage and a held-out stage. No certified episode (401,912 evaluation, 400,806 held-out) had an avoidable shortfall above the tolerance, and every testable state (9,508, 9,176) broke when the reserve was cut by more than one step's energy. The unshielded PPO policies saved no simulated fuel over a load-following rule, so the pre-registered give-back ratio is undefined; by the frozen litre rule, (R*, C) burned less simulated fuel than a forecast-free rollout shield, which with historical bounds kept the generator on all day, in all four pre-registered cells at both stages. Certification cost little at small forecast error and removed the policies' load shedding; at the realistic error bound it more than doubled their simulated fuel. We report every pre-registered quantity, every deviation and every limitation.
