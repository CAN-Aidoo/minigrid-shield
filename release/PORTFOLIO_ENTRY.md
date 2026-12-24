# Portfolio entry
**Title:** A closed-form reserve certificate for learned minigrid dispatch (submitted to IEEE L-CSS; synthetic simulation only)

**One-line result:** A one-line battery-reserve check plus a generator-commitment condition kept learned dispatch policies free of avoidable load shedding in 401,912 + 400,806 certified simulated episodes; its fuel price was small with good forecasts and more than doubled the policies' fuel at a naive forecaster's error.

**Image:** `assets/banner.png`

**Links:** GitHub https://github.com/CAN-Aidoo/minigrid-shield · preprint: https://doi.org/10.31224/9162 (engrXiv) · code DOI: https://doi.org/10.5281/zenodo.25422336

**Skills shown:** control-oriented safety certificates (closed-form reserves, invariants, proofs); reinforcement learning (PPO, Stable-Baselines3); mixed-integer MPC (HiGHS); power-system simulation (PV, battery, diesel, pvlib); pre-registration, two-stage held-out evaluation and bootstrap statistics; reproducible pipelines (`make all`, provenance manifests).

**Honest caveats:** simulation only, one synthetic plant; the learned policies did not beat the rule-based dispatcher on fuel.
