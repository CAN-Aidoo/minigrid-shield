# Zenodo record (code and data)
Machine-readable copy: [`.zenodo.json`](../.zenodo.json) at the repository root (Zenodo reads it when the GitHub release is archived).

- **Resource type:** Software
- **Title:** A Closed-Form Reserve Certificate for Learned Minigrid Dispatch: Sound in Simulation, Costly at Realistic Forecast Error: code and data
- **Creators:** Aidoo, Clement (CANLABS; ORCID 0009-0005-6893-2677)
- **Version:** 1.0.0 (must match the git tag `v1.0.0` and `CITATION.cff`)
- **Licence:** MIT (code). Paper text, figures and generated data: CC BY 4.0 (stated in the description and notes, because a Zenodo record carries one licence field).
- **Keywords:** minigrid; safe reinforcement learning; shielding; battery reserve; diesel generator; forecast uncertainty; pre-registration; synthetic simulation
- **Description (plain text, numbers identical to `paper/numbers.tex`):**

  Code, synthetic data generator, pre-registered protocol, scored results and analysis for the paper "A Closed-Form Reserve Certificate for Learned Minigrid Dispatch: Sound in Simulation, Costly at Realistic Forecast Error". A closed-form battery reserve R* and a generator-commitment condition C certify a learned dispatch policy for an off-grid PV-battery-diesel minigrid. In synthetic simulation only, on a pre-registered evaluation stage and a held-out stage, no certified episode (401,912 evaluation, 400,806 held-out) had an avoidable shortfall above the tolerance, and every testable state (9,508, 9,176) broke when the reserve was cut by more than one step's energy. The unshielded PPO policies saved no simulated fuel over a load-following rule; certification cost little at small forecast error and more than doubled the policies' simulated fuel at the realistic error bound. Licences: code MIT; paper text, figures and generated data CC BY 4.0. `make all` regenerates every number in the papers.

- **Related identifiers:**
  - Is derived from: https://github.com/CAN-Aidoo/minigrid-shield
  - Is documented by (frozen pre-registered protocol): https://github.com/CAN-Aidoo/minigrid-shield/blob/1069edc/PROTOCOL.md
  - Is supplement to: PREPRINT DOI or arXiv identifier, add it in the Zenodo web editor after the preprint is posted (not in `.zenodo.json`: an invalid placeholder would make Zenodo's GitHub archiving fail)
- **Funding:** none. **Validation level:** simulation only, synthetic data.
