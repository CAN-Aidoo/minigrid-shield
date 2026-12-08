# G0 Charter ruling: Certified battery reserve for learned minigrid dispatch (working title)
Charter steward (S5), 2026-12-08. Packet reviewed: `.lab/gates/G0_packet.md` (uncommitted working copy; repo HEAD `ddbb677`).
Files read: `.lab/QUESTION.md`, `.lab/gates/G0_novelty.md`, `.lab/gates/threat_check.md`, `.lab/gates/venue.md`, `lit/landscape.md`,
`lit/sources.csv`, `.lab/ALERTS.md`, `.lab/BUDGET.md`, `.lab/STATE.md`, `.lab/OWNERS.md`, `.lab/TASKS.md`. `.lab/GATE_LOG.md` does not exist
(first gate; noted, not a fault). Structural lint MEASURED: `python3 -I tools/labcheck.py` -> "0 error(s), 0 warning(s)", including
"verbatim  G0 packet carries the sharper question verbatim".
This ruling advises the author. Only the author approves G0, with `/canlabs-research-os:lab-gate`.

## 1. Verbatim check (decision-critical text)
- Original question, packet line 10 vs `.lab/QUESTION.md` line 2: **identical** (MEASURED, Python string comparison).
- Revised question including all three refutation clauses, packet line 13 vs `.lab/gates/G0_novelty.md` line 12: **identical** (MEASURED).
  No dropped clause, no changed symbol.
- Novelty scores, packet line 21 (new 3, matters 3, answerable 4, negative-result value 4, class 3) match `G0_novelty.md` lines 21-25. PASS.
- Open alerts, packet line 6: **abbreviated, not verbatim** (gates.md requires "each line verbatim from .lab/ALERTS.md"). FAIL, Director fix D3.

## 2. Spot-checks of packet claims against sources (opened this task via alphaXiv `answer_pdf_queries`)
| Packet claim | Source | Result |
|---|---|---|
| Nekoei: 24% less fuel than industry heuristic, zero violations (line 15) | arXiv:2512.01046 p.1: "achieves a 24% reduction in fuel consumption without increasing battery degradation"; p.8: "We verified that none of the constraints are violated" | CONFIRMED |
| Nekoei: wind + battery + 2 gensets, no PV (line 23) | p.5: "a remote microgrid composed of a wind turbine, a battery and two fuel gensets" | CONFIRMED |
| Nekoei: 9-min rollout, forecasts unused (line 23) | p.8: "simulating the environment with the digital twin over a 9-minute period"; "so they are not used here" | CONFIRMED |
| Nekoei: generators sized above peak (line 23) | p.6: "Demand ranges from 180 to 540 kW"; p.7: gensets "maximum power of 440 kW", "nominal capacity of 400 kW" (two units) | CONFIRMED |
| Nekoei: "no inverter limit" (line 23) | p.6: battery power "limited by the battery nominal power of 600 kW"; p.7: SoC "10%, or 5% as a reserve in case of emergency" | PARTLY: no separate inverter model, but a battery power limit and an emergency SoC reserve exist. Wording fix, condition C6 |
| Looney: iff battery readiness boundary, resource-limited regime (line 24) | arXiv:2610.40078 p.9: "A state is viable if and only if its battery energy meets or exceeds the readiness boundary"; "resource-limited when ϕ = +∞" | CONFIRMED, with nuance: the computed boundary is only conservative, p.12 eq. (14b) (sufficient, not shown necessary). This sharpens our tightness delta; condition C6 |
| Looney: offline DP with Gurobi, hourly, grid-connected, no generator-start transients (line 24) | p.18: "Apple M4 computer with Gurobi", "total of 53.3 hours"; p.25: "Hourly resolution does not represent subhourly frequency, voltage, or generator-start transients." | CONFIRMED |
| Looney: measured cost premium | p.26: "$383.92, or 0.30%" | CONFIRMED |
| Hussain 2018 not checked (line 27) | Looney p.21: Hussain's n-interval cut "just ensures the battery has enough charge to cover the first n islanded intervals"; p.22: it "varies with forecast net load" | NEW RISK: this is the closest published analogue of R*, and Looney already benchmarks it (Table 2). AMBER raised; condition C1 |

## 3. G0 checklist
| # | Item | Verdict | Evidence / fix |
|---|---|---|---|
| 1 | Thesis fit (frugal AI, safety that costs nothing to run, checkability) | PASS | Packet line 13: "no solver and no rollout"; line 26: "O(H) certificate". Runs on 2 vCPU (line 34). Zero fitted parameters in R* (`G0_novelty.md` line 48). |
| 2 | Falsifiable, refutation stated | PASS (conditional) | Three refutation clauses in packet line 13. The third depends on "a margin pre-registered at G1", and "avoidable shortfall" is defined only in outline (`G0_novelty.md` line 18). Both must be fixed numerically at G1 (C2). |
| 3 | Negative result meaningful | PASS | Packet line 18; `G0_novelty.md` lines 53-55 give negative and null readings, both publishable (Charter 9). |
| 4 | Novelty evidence: search trail, named threats | PASS with gaps | 20-row search log (`lit/landscape.md` lines 94-115) + 7 queries (`G0_novelty.md` line 84); threats ranked (landscape lines 50-59, novelty lines 57-62); "What is NOT claimed as new" stated (packet line 26). Gaps: Hussain 2018 unopened (C1); Looney, P1, P2 and B1 are not in `lit/sources.csv` (MEASURED: grep finds no "looney"; 30 rows) (C3). |
| 5 | Venue screen (predatory check, unverified facts flagged) | PASS | `venue.md` lines 23-25: L-CSS, PES Letters and IEEE TSG are IEEE society journals, predatory check pass; cached-copy dates and UNVERIFIED rankings flagged (lines 7-10). Note: `venue.md` and `landscape.md` were written for the original question and `venue.md` line 4 says "Class: standard"; re-screen fit against the revised question after the author decides (C7). |
| 6 | Feasibility vs real resources | PASS (conditional) | Packet lines 34-35 (MEASURED pvlib/pymgrid present; torch and stable-baselines3 absent; data hosts blocked; synthetic primary data). RL training cost on 2 vCPU is INFERENCE only (line 40). Benchmark before G1 (C4). |
| 7 | Dual use | PASS | Packet line 42. I agree: civilian minigrid dispatch, simulation only, no security-relevant capability. |
| 8 | Licences of data and models | PARTIAL | Only pymgrid (LGPL-3.0) is in the packet (line 42). Landscape lines 72-73: SCU data CC BY-NC 4.0 (unreachable anyway), Nair repo has no licence file. Packet must state these, that no Nair or SCU data are copied, and that project code is MIT and paper/figures/data CC BY 4.0 (Charter 1) (D4). |
| 9 | Authorship and AI-disclosure plan | FAIL (Director fix) | Packet has no authorship line or AI-use plan. `.lab/QUESTION.md` line 4: author Clement Aidoo, co-authors none; `venue.md` line 23: L-CSS wants AI-generated text disclosed in acknowledgments. Add both (D5, C5). |
| 10 | Budget class | PASS (decision open) | 3/35 used (`.lab/BUDGET.md`). Packet proposes "note"; `.lab/STATE.md` line 2 says "standard". Author decides (packet Decision 2); coordinator then updates STATE.md (C8). |
| 11 | Author ownership of the question | PARTIAL (Director fix) | Packet line 9 says the wording was "drafted by the Research Director from the author's choice, to be confirmed by the author here", and Decision 1 asks him to approve the revision. It does not say plainly that the author has never seen the original wording, does not ask him to confirm it, and does not flag that the revised question moves away from his chosen topic. The provenance in `.lab/QUESTION.md` line 5 is topic 4, "offline safe RL for off-grid solar minigrids". Neither question involves offline RL (learning from a fixed dataset). The author must say what "offline" meant (D1, D2). |

## 4. Schedule pressure
No external deadline applies. L-CSS and PES Letters are rolling (`venue.md` line 47). The 2027-02-23 target is self-set, and `venue.md` line 71 already says "do not cut a gate to hit a date". The author asked for a paper he can finish quickly (`.lab/QUESTION.md` line 12). That is fine as scope guidance: the "note" class already narrows scope. It is not a reason to thin the held-out run, the red team, citation verification or the outside reader. If time gets short, drop the standard upgrade, the hourly pymgrid second setting and the perfect-forecast MPC upper bound, in that order. Keep the adversarial tightness test, the held-out run and the rollout-shield comparator.

## 5. Fixes that belong to the Director (do these before the packet goes to the author)
- **D1.** Under "Question", say plainly: "You have not yet seen or confirmed the original wording; it was drafted by the Research Director from your choice of topic 4." Ask the author to confirm or edit the original wording as a statement of his intent, separately from the revision.
- **D2.** Add a decision: say that the revision turns "can a shield let RL cut fuel and unserved energy" into "is a closed-form reserve sound and tight, and what fuel does it give back". Ask the author whether "offline" in his topic meant offline RL (training from logged data). If it did, that is an unaddressed part of his choice and the question must be revisited.
- **D3.** Copy both open AMBER lines, and the charter-steward AMBER added today, verbatim into "Open alerts".
- **D4.** Add the missing header fields: `Commit:` (after the commit) and a "Read these first" list of at most five paths. Add the exact commands `/canlabs-research-os:lab-gate approve G0 <note>` and `/canlabs-research-os:lab-gate reject G0 <reason>`. Expand the licence line as in checklist item 8. Fill "Charter steward verdict" with this verdict and its conditions.
- **D5.** Add an authorship and AI-use line: sole human author Clement Aidoo (CANLABS). Use the Charter template for the AI-use statement, placed in the acknowledgments per L-CSS.
- **D6.** Make the Hussain timing consistent. Packet line 27 says "before G1", `G0_novelty.md` line 59 says "before G3". Use before G1, because a match triggers a G0 re-run (`G0_novelty.md` line 61).

## 6. Conditions for the author's approval note (numbered, checkable later)
1. Before G1, Hussain, Bui and Kim 2018 (the robust n-interval battery SoC cut, Eq. 13) is opened and compared with R*(d, ε, κ). The comparison goes in `G0_novelty.md` or an addendum. If R* reduces to that cut, the paper claims the reserve as reuse only and G0 is re-run per `G0_novelty.md` line 61.
2. `PROTOCOL.md` at G1 fixes four things in numbers before any scored result: the fallback that defines "avoidable shortfall", the fuel give-back margin used in refutation clause 3, the ε levels, and the calibration-day set for the realistic ε. The calibration set must not overlap `heldout/`.
3. Before G1, the literature-scout adds arXiv:2610.40078 (Looney et al.) and the other sources the novelty analyst opened (P1, P2, B1) to `lit/sources.csv` and `paper/refs.bib`. Each row gets a verbatim quote.
4. Before G1, a pilot benchmark on development data only (labelled pilot) measures RL training wall-time on this 2-vCPU workspace for one configuration. The Director confirms the planned seeds × cells fit, or the experiment grid is cut and the cut is recorded.
5. The paper lists only humans as authors. AI assistance is disclosed with the Charter AI-use statement in every version (preprint, submission, camera-ready).
6. Characterisations of prior work stay exact. Nekoei et al. have a 600 kW battery power limit and a 5% emergency SoC reserve, so the claim is "no separate inverter limit", not "no power limit". Looney et al.'s exact boundary is iff by definition, but their computed boundary is only shown to be conservative. "Undersized generators are common in sub-Saharan minigrids" stays out of the paper unless sourced.
7. After the author decides on question and class, the venue-strategist re-screens the venue fit and calendar in `venue.md` against the approved question. Venue pages are re-checked live before G3 (`venue.md` line 7).
8. The project-coordinator updates `.lab/STATE.md` class and `.lab/BUDGET.md` limit to match the class the author approves.
9. Every data series in the paper is labelled synthetic or simulated where it is, and the abstract states "simulation only" (Charter 2).

## VERDICT: APPROVE-FOR-HUMAN with conditions
No Charter item is broken. The question is falsifiable with three stated refutation clauses. The negative result is informative. The threat list is known and was spot-verified against both main threats. Resources are real but RL cost is unbenchmarked. Fixes D1-D6 are presentation and completeness edits the Director makes before sending. D1 and D2 matter most: the author must see that he is confirming a question he has not yet read, and one that has moved away from the topic he chose. Approval should carry conditions 1-9.
