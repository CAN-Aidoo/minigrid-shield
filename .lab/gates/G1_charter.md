# G1 Charter ruling: Certified battery reserve for learned minigrid dispatch (working title)
Charter steward (S5), 2026-12-08. Packet reviewed: `.lab/gates/G1_packet.md` at HEAD `8c89645` (= `origin/main`, MEASURED with
`git ls-remote origin`: `8c896457... refs/heads/main`). Working tree clean except `.lab/BUDGET.md` (this review's spawn line).
This ruling advises the author. Only the author approves G1, with `/canlabs-research-os:lab-gate`.

Files read: `.lab/gates/G1_packet.md`, `PROTOCOL.md` (all), `analysis/POWER.md` (all, including "Independent statistician review"),
`heldout/README.md`, `experiments/FEASIBILITY.md`, `experiments/PILOT.md`, `.lab/ALERTS.md`, `.lab/STATE.md`, `.lab/TASKS.md`,
`.lab/OWNERS.md`, `.lab/QUESTION.md`, `.lab/BUDGET.md`, `.lab/GATE_LOG.md`, `.lab/DEVIATIONS.md`, `.lab/gates.json` (read only),
`.lab/gates/G0_charter.md`, `.lab/gates/G0_packet.md`, `.lab/gates/G0_novelty.md` (lines 12-21, 80-82), `.lab/gates/G0_addendum_hussain.md`,
`hardware/TEST_PROTOCOL.md` (template), `analysis/design_calibration.json` (keys), `lit/sources.csv` (rows 32-36).
Commands run (all MEASURED):
- `python3 /home/claude/canlabs-research-os/hooks/scripts/gate.py status`: G0 approved 2026-12-08T08:14:32Z at `1021a72d`; G1-G4 open.
- `python3 -I analysis/power.py sensitivity` (reads, does not write, `design_calibration.json`; `cmp` before/after identical):
  "6 | 300 | 0.02 | 8.0 | 0.76 | 0.003 | 0.71"; "300 -> 0.0099, 600 -> 0.0050"; "total 480049 cpu-s = 2.78 days wall, slack 0.074".
- `python3 -m pytest -q experiments/sim/tests`: "40 passed in 3.09s".
- `make_scenario(MinigridParams(), 1000000)`: "refused: ValueError seed >= HELDOUT_SEED_MIN is reserved for heldout/ (closed until G2)".
- `git log --all` tree listing: the only paths under `heldout/` or `results/` ever committed are `heldout/README.md`,
  `results/.gitkeep`, `results/README.md`, `results/pilot/.gitkeep`. `results/pilot/` holds only `.gitkeep`.
- `labcheck.py` before writing this file: "0 error(s), 0 warning(s)", budget "8/12 instances (note)".

## 1. Verbatim checks (compared in code, Python string equality)
| Text | Copy | Source | Result |
|---|---|---|---|
| Research question incl. all three refutation clauses | `PROTOCOL.md:14` | `.lab/gates/G0_packet.md:19` | **IDENTICAL** (1,101 characters each) |
| Same | `PROTOCOL.md:14` | `.lab/gates/G0_novelty.md:12` | IDENTICAL except the enclosing quotation marks in the novelty file (difflib: only `"` inserted at both ends). PASS |
| G0 approval note, labelled "verbatim" | `PROTOCOL.md:16` | `.lab/gates.json` G0 note / `.lab/GATE_LOG.md:1` | **NOT identical**: PROTOCOL drops the final sentence "(Typed by the author in chat 2026-12-08; run by the Research Director because the slash command is not installed in this session.)". Provenance, not a threshold, but the word "verbatim" is false. Fix DF7 |
| Open alerts | `G1_packet.md:31-35` | `.lab/ALERTS.md:3-7` | IDENTICAL (all five lines). PASS |
| Thresholds quoted in packet (10 pp, 99.17%, family of 6, 1.05 E_step, 300 + 300 days, MPC 100 + 100) | `G1_packet.md:13-17` | `PROTOCOL.md:71-72, 136-140, 369-379` | match. PASS |
| D3 as put to the author | `G1_packet.md:40` | `PROTOCOL.md:59-66, 372-375` | **Incomplete**: the packet omits that clause 3, unrestricted in the G0-approved question, is not tested at ε = 92 kW, the level D4 adopts as the *realistic* forecast error. Fix DF1 |

## 2. G1 checklist
| # | Item | Verdict | Evidence / fix |
|---|---|---|---|
| 1 | All nine PROTOCOL sections present | PASS | Headings `PROTOCOL.md:11, 41, 80, 146, 213, 270, 304, 329, 342`, plus `## Deviations` (`:382`). |
| 2 | Committed and pushed before any scored result | PASS | Protocol commit `243dbf0` (2026-12-08 09:31:25), packet `8c89645` = remote main (ls-remote). No scored file exists or ever existed under `results/` (git history listing above). Push *time* is not recorded in the packet (gates.md asks for it): DF8. Any pre-freeze edit (DF2-DF6) needs a new commit and push before approval; gate.py checks this. |
| 3 | Held-out defined by generator and seeds, not generated, absent from history | PASS | `heldout/README.md:4, 9-18`; seeds 1,000,000-1,000,319 disjoint from all others (`PROTOCOL.md:130-140`); refusal MEASURED above and tested (`test_sim.py:57`); no held-out file in any commit or on disk (`find` found only the README). `design_calibration.json` uses seeds 300-399 only (its `calibration_seeds`). Wording conflict: `PROTOCOL.md:143-144` says the set is "generated only after G1 and opened only after G2"; `heldout/README.md:21-22` says nothing is computed before G2. The stricter README must govern: DF5. |
| 4 | Thresholds and tests fixed in numbers | PASS | Q1 τ_A 1e-6 kWh (`:49-50`); Q2 1.05 E_step, `worst` mode (`:71, 219-222`); Q3 m = 0.10, m_L = 0.01 x LF, Bonferroni 99.17% over 6, ratio/litre switch at the 99.17% bound of S, +inf rule, Q3 overall rule (`:72, 224-234`); MPC classifier at 0.5 (`:236-239`); exclusion, crash, timeout rules (`:247-261`); two-stage rule (`:262-266`). |
| 5 | Every threshold justified | PASS with one gap | τ_A: 10x ledger tolerance (`:49-50`). 1.05: "more than one step's energy" in clause 2. m = 0.10: precision plus operator-choice argument, "no published anchor found" stated (`:369-371`). m_L leniency disclosed (`:233-234`). 0.5: G0 negative-result wording (`:238-239`). ε, d, κ_u rules: stated before computing (`:148-168`). **Gap:** the clause-3 eligibility rule (`:59-61`) has no justification for its 50% feasibility cut, and its second test (median R* <= median forecast-free reserve) admits a cell only where the hypothesis is expected to win; see finding G-1. |
| 6 | Discriminating design: the design samples the cells where hypotheses diverge | PASS with two caveats | `PROTOCOL.md:184-193`. Rows 1 (κ 1.2, ε 0/13/53), 4 (MPC classifier, every cell), 5-6 (soundness and tightness with random, never-on and adversarial inner policies) and 7 (stress, 2ε) genuinely separate the hypotheses. Caveat (a): row 2 (κ 1.0) is not discriminating: the forecast-free shield *is* the always-on fallback there (`:111-112`, POWER.md:99-100 "power is not the issue, the test documents the regime"), so ΔG << 0 holds by construction; see G-1. Caveat (b): the power-limited failure mode that motivated C (competing hypothesis in Q1, `:70`) is sampled only by V15 on DEV days at P_inv = 90 kW; scored cells run at P_inv = 120 kW, where `shieldcheck` found no case (`:23-24`). Whether C is exercised in scored cells must be reported: DF4. |
| 7 | Nothing lets goalposts move after data | PASS with conditions | No optional stopping (`:336`), final checkpoint (`:101-102`), no seed replacement for bad policies (`:250-251`), population fixed before controllers run (`:248-249`), counterexample-vs-bug rule (`:253-255`), primary design never cut (`:333-334`). Residual movable points: (i) D1-D5 alternatives still printed (`:28-29, 365-380`): closed only by the approval note (condition 1); (ii) C, the forecast-free shield and the MPC are not yet implemented (FEASIBILITY.md:6-8), so their code is written after freeze: condition 4; (iii) no pre-ordered cut covers an MPC overrun: DF6; (iv) `PILOT.md:63` recommends adding seeds 6-10 to a cell that "survives"; PROTOCOL:336 forbids it and governs (condition 5). |
| 8 | Validation checks with numeric tolerances | PASS | V1-V26 with tolerances (`:271-300`), all before any scored run. Minor: V12 still counts a break at > 1e-9 kWh (`:275-276`), the threshold F4 rejected for Q2; V12 is an instrument check, not a decision, so non-blocking; align or label (DF9). |
| 9 | Exclusion and crash rules | PASS | `:247-261`, F10 "fewer than 6 valid policies" (`:252`). |
| 10 | Pilot runs listed, labelled, development data only | PASS | `PILOT.md:1-7` (DEV seeds 0-39, 50-59; nothing in `results/`); `power.py` uses calibration seeds 300-399 and DEV 0-19 only (`power.py:19, 389`). Calibration ran LF and LF-under-shields on 300-399 for one SD; disclosed (POWER.md:8-9). |
| 11 | Hardware safety sign-off | N/A | Simulation only (`PROTOCOL.md:339`); `hardware/TEST_PROTOCOL.md` is the unfilled template, nothing to freeze. |
| 12 | Statistician sign-off | PASS (verified here) | POWER.md:228-230 is conditional on F1-F13. The packet says "all applied" (`G1_packet.md:27`); that is the Director's claim, not the statistician's. I checked each F against the text (section 3 below): all applied. A countersign line by the statistician is still missing (DF3). |
| 13 | Lead feasibility sign-off | PASS (not independent) | `FEASIBILITY.md:11`: "FEASIBLE, conditional on V1-V15 passing in P2", signed by the Research Director in the experiment-lead role; theory-lead sign-off waived "for a note-class letter". `PROTOCOL.md:7` still says "**pending**" (DF7). The waiver conflicts with "soundness rests on the proof" (`:203`) and "the proof is theory-lead's" (`:322-323`): no proof exists (`theory/` holds only `.gitkeep`). Condition 6. |
| 14 | Compute feasibility vs cap | PASS, thin | 2.78 days MEASURED; about 2.91 days with F7 modes (hand arithmetic, `:177-179`; I re-did it: 502,884 cpu-s = 2.910 days, slack 2.99%). MPC MILP cost is a 5x-LP assumption (UNVERIFIED, PILOT.md:40) and the MPC is not implemented. See section 7. |

## 3. Statistician fixes F1-F13: are they really in PROTOCOL.md?
| F | Required (POWER.md) | In PROTOCOL.md | Verdict |
|---|---|---|---|
| F1 | Bonferroni only, no Holm | `:228` "no Holm step and no p-values decide anything"; grep finds no other "Holm" | APPLIED |
| F2 | Switch on 99.17% lower bound of S; three litre outcomes; +inf replicate rule | `:72`, `:227`, `:230-233` | APPLIED |
| F3 | Decide 300 days or state 0.47-0.9 | Option (a): `:175-177`, `:198-202`, D5 `:378-380`; 0.76 reproduced (sensitivity output above) | APPLIED |
| F4 | τ_A = 1e-6 for Q2 breaks; name `worst` | `:71`, `:219-222` | APPLIED (V12 residual, DF9) |
| F5 | Add κ 0.5 or say why not | Said why: `:62-66`, D3 `:372-375` | APPLIED |
| F6 | Q3 aggregate rule; classifier replaces "G >= 0.5" | `:72` "Q3 overall (F6)"; `:34-36` | APPLIED |
| F7 | Per-distinct-day headline; `worst`/`bang` for RL and MPC | `:70`, `:121-123`, `:202-204`, `:214-217`; bounds 0.0099/0.0050 reproduced | APPLIED |
| F8 | Counterexample is a result | `:253-255` | APPLIED |
| F9 | D1-D4 closed in frozen text | `:365-380`: each "adopted" with alternative listed; closed only when the approval note records the choices | APPLIED, completes at approval (condition 1) |
| F10 | "Fewer than 6 valid"; primary first; cut (3) secondary only; 1.99 days | `:252`, `:205-208`, `:330-334`, `:175` | APPLIED |
| F11 | Two-way bootstrap wording; paired t not Welch | `:225-229`; no "Welch" in PROTOCOL | APPLIED |
| F12 | Stages not independent replications | `:263-266`, `:321-322` | APPLIED |
| F13 | Signature line | `:5-7` | APPLIED (but `:7` feasibility "pending" is stale, DF7) |

## 4. G0 charter conditions 1-9 (`.lab/gates/G0_charter.md:56-64`)
| # | Condition (short) | Status | Evidence |
|---|---|---|---|
| 1 | Open Hussain 2018, compare with R* before G1 | **MET** | `G0_addendum_hussain.md:28-36` (R* generalises Eq. 13; special case κ = 0, ε = 0; re-run trigger not met); `TASKS.md:8`; binding scope in `PROTOCOL.md:17-20`; V8 checks the special case (`:274`). The AMBER at `ALERTS.md:5` is resolved in substance but still open in the file. |
| 2 | Fallback, margin, ε levels, calibration set fixed in numbers; no overlap with held-out | **MET** | Fallback `:43-45`; margin m = 0.10 `:72, 369`; ε {0, 13, 53, 92} `:148`; calibration 300-399 `:135`, disjoint `:139-140`, V22 `:294`. |
| 3 | Looney, P1, P2, B1 in `sources.csv` and `refs.bib` | **MET** | `lit/sources.csv:32-36` (looney2026readiness, hussain2018proactive, parasolpy2026sequentpeak = P1, ren2023storage = P2, barley1995optimal = B1); labcheck "35 sources, 35 BibTeX entries". Quote fields not audited here (citation-verifier, G3). |
| 4 | Pilot on DEV; grid fits or cut recorded | **MET** | `PILOT.md` (1,948 steps/s, 10-16 days for the full grid); cut recorded `PROTOCOL.md:171-179`. |
| 5 | Human-only authorship; AI disclosure in every version | **CARRIES to G3/G4** | Plan stated: `G1_packet.md:7`, `PROTOCOL.md:340`. Checkable only in the manuscript and each posted version. |
| 6 | Exact characterisation of Nekoei, Looney; no unsourced "undersized generators are common" | **CARRIES to G3**, recorded | `PROTOCOL.md:324-327` lists all three. Not in the forbidden-phrasings list (`:363-364`), which is the list the writer will check: DF2. |
| 7 | Venue re-screen against the approved question | **NOT MET, carries** | `venue.md` last committed `ddbb677` (2026-12-08 01:10), before G0 approval (08:14); it still describes the original question and "Class: standard". Due before the G2 go/no-go (G0 packet line 36). Condition 7. |
| 8 | STATE.md class and BUDGET.md limit match the approved class | **PARTLY MET** | `STATE.md:2` "Class: note" (correct) but `STATE.md:3-5` still say "condition 1 first" and "Awaiting G0". `BUDGET.md:2` still "Class: standard · Limit: 35 instances". labcheck derives 8/12; the packet says "9/12" (`G1_packet.md:2`). DF8. |
| 9 | Synthetic/simulated labels; "simulation only" in abstract | **CARRIES to G3**, partly built in | `PROTOCOL.md:39, 124-125, 313, 343-344, 363-364`. But the claim templates themselves break the rule: DF2 / finding G-3. |

## 5. Goalpost and claim-integrity findings
**G-1 Clause 3 of the G0-approved question is narrowed asymmetrically (decision for the author).** The question approved at G0
refutes "if the closed-form shield gives back more fuel than the rollout shield beyond a margin pre-registered at G1", with no
restriction on ε or κ (`PROTOCOL.md:14`). The protocol tests it only at 6 "eligible" cells (`:59-61`, `:72`). Two asymmetries:
- Excluded: ε = 92 kW at every κ, which D4 adopts as the realistic forecast error (`:376-377`), where R* is infeasible on 95-100%
  of calibration days (POWER.md:34) and the protocol's own discriminating design predicts ΔG > 0 (`:188`). This is the cell where
  clause 3 would most plausibly fire. The stated reason ("the forecast band is wider than the forecast-free band by construction",
  `:373-374`) is true, and it means the outcome there is close to predetermined.
- Included: κ = 1.0 at ε 0/13/53, where the forecast-free shield is identical to the fallback (`:111-112`), so ΔG << 0 is also
  close to predetermined, in the hypothesis's favour. Three of the six family tests are of this kind.
The rule was fixed from reserve values, not from any fuel or shortfall outcome, so this is not data-driven goalpost moving. But a
reader sees a refutation clause excluded where it predictably bites and a family padded where it predictably passes. Under
Charter 3 and 9 this is acceptable only if (a) the author consciously accepts the narrowing of a clause he approved at G0 (condition
2), and (b) the paper says both things plainly (condition 3). The packet's D3 line does not tell him either (DF1).

**G-2 "Soundness rests on the proof", but there is no proof and the theory sign-off is waived.** `PROTOCOL.md:203` and `:322-323`
vs `FEASIBILITY.md:11-12` and an empty `theory/`. The Q1 search (0.0099 per day per stage) supports "no counterexample in a search
of this size" only, as the protocol itself says. Without a written, checked proof the paper may not say "proved", "provably" or
"guaranteed" about (R*, C). Condition 6.

**G-3 The claim templates violate the protocol's own forbidden-phrasing rule and charter condition 9.** `:364` forbids "any fuel
saving without the words "simulated" and "synthetic"", yet the Q3 template (`:356-359`) and the MPC-class templates (`:360-361`)
state fuel give-back with neither word; the Q2 template (`:354-355`) has no scope at all; the Q1 template (`:352-353`) says "in
simulation" but not "synthetic". "The guarantee, not the policy, costs the fuel" (`:360-361`) and negative result (b) "RL fuel claims
made without a forecast-error-aware certificate overstate deployable savings" (`:35-36`) generalise from one synthetic single-bus
simulation to deployment (Charter 2 and 9). Templates are frozen at G1, so this must be fixed before the freeze (DF2).

**G-4 Charter condition 6 is recorded but not enforced.** The three prior-work constraints sit in "What we will not be able to claim"
(`:324-327`) but not in the forbidden phrasings (`:363-364`). DF2.

**G-5 Per-cell Q3 template invites cherry-picking.** "At [ε] and κ = [κ], ..." (`:356`) can be filled for a supported cell while
others are inconclusive. The abstract must carry the Q3 overall decision (`:72`) and the per-cell report must list all six cells
(DF2, condition 3).

**G-6 MPC overrun has no pre-ordered response.** The cuts (`:331-334`) touch only secondary training; the MPC is "never cut" and is
costed at an UNVERIFIED 5x LP time with a 1.0 s per-solve limit. A slow MILP would force an unplanned deviation mid-P3 with ~3% slack.
DF6.

**G-7 Q1 population is narrower than clause 1's words.** Clause 1 says "any held-out episode whose errors stay inside ε"; the
protocol's "certified episode" adds R* <= soc_max at every step, soc0 >= R*_0 and C satisfiable at t = 0 (`:51-53`). Fixed before any
controller runs and non-certified episodes are tabulated (`:217-218`), so acceptable, but it is a refinement of a G0 clause and the
paper must state the definition with the Q1 result (condition 3).

## 6. POWER.md: main body (100-day plan) versus PROTOCOL (300 days, D5)
POWER.md sections 3 and 6 still state the 100-day design: "averaged over 100 days" (`:55`), "per distinct day <= 0.030 (100 days
per stage)" (`:43`), "8 give about 0.9" (`:91-92`, the independent-day figure the review showed to be overstated) and "100 evaluation
+ 100 held-out days ... 2.44 days wall" (`:133`). The 300-day numbers appear only in the review section (`:83-90`, `:196`).
**Ruling: not blocking for G1.** The frozen document is PROTOCOL.md; its sample size and power (`:198-204`) and budget (`:175-179`)
are the 300-day figures, and I reproduced them from `power.py sensitivity` in this task. POWER.md is a statistician-owned supporting
file, editable after G1, and every 100-day statement in it is labelled or superseded by the review section that PROTOCOL cites.
**But** it must be reconciled before any scored run: a stranger following PROTOCOL 4.4 to POWER.md would read 0.9 power and 100
days. Fix DF3 (prefer before approval; it is a 10-line note) and condition 8.

## 7. Schedule pressure
No external deadline (L-CSS rolling; target self-set, `G0_packet.md:3`). The binding pressure is compute: about 3% slack under the
3-day cap, with three comparators (C, forecast-free shield, MILP MPC) still to be built and a workspace that has already been
replaced once (`FEASIBILITY.md:9-10`). Ruling: the cap is a resource limit, not a reason to thin a quality step. If the projection
breaks the cap, apply the pre-ordered cuts (`:331-334`) and the MPC contingency (DF6); never cut the held-out run, the validation
suite V1-V26, the Q2 adversarial test, the red team, citation verification or the outside reader. If even those cuts do not fit,
reduce the number of ε levels by a dated deviation *before* any scored run, not seeds or held-out days.

## 8. Fixes for the Director (before the packet goes to the author)
Required (PROTOCOL.md is append-only after G1, so these must land in the frozen text; protocol-architect edits, Director commits and pushes):
- **DF1 (packet).** Rewrite D3 in `G1_packet.md` so the author sees: "Clause 3 as you approved it at G0 is unrestricted. The protocol
  tests it at 6 cells and NOT at ε = 92 kW, the realistic forecast error adopted in D4, where R* is infeasible on 95-100% of
  calibration days and ΔG > 0 is expected; 3 of the 6 tested cells (κ 1.0) favour R* by construction because the forecast-free shield
  is the always-on fallback there. Accept this narrowing, or choose: (b) test clause 3 at ε = 92 as well (family 8 or 9), or (c) keep
  6 tests but report κ 1.0 as structural and base the 'forecast conditioning pays' claim on κ 1.2 only." Copy the eligibility rule
  verbatim from `PROTOCOL.md:59-61`.
- **DF2 (PROTOCOL section 9 and section 1).** (a) Add "simulated" and "synthetic" to every claim template (Q1, Q2, Q3 supported/
  refuted/inconclusive, both MPC-class lines); scope "the guarantee, not the policy, costs the fuel" to "in this synthetic
  simulation". (b) Rewrite `:35-36` negative result (b) to "... so, in this simulated setting, RL fuel savings reported without a
  forecast-error-aware certificate overstate what a certified dispatcher keeps"; drop "deployable". (c) Add to forbidden phrasings:
  "no power limit" for Nekoei et al. (say "no separate inverter limit"); any statement that Looney et al.'s computed boundary is
  necessary or tight; "undersized generators are common" unless SOURCED; "new reserve formula" or equivalent; "proved/provably/
  guaranteed" for (R*, C) unless condition 6 is met. (d) Add: the abstract reports the Q3 overall decision (`:72`), and any per-cell
  Q3 sentence lists all six family cells with their decisions; κ 1.0 support is described as "forecast-free certification is
  impossible at κ = 1.0".
- **DF3 (POWER.md, statistician).** Add a dated note at the top of POWER.md: "Adopted at G1 (D5): 300 + 300 evaluation/held-out days
  for non-MPC controllers, MPC 100 + 100, Q2 20 + 20. Sections 3 (Q1 precision, Q3 power table and the 8-seed 'about 0.9'), and 6
  (2.44 days) describe the 100-day planning basis and are superseded by the review section: power about 0.76 worst case, Q1 per-day
  bound 0.0099 per stage, 480,049 cpu-s = 2.78 days." Plus a countersign line: "F1-F13 verified applied in PROTOCOL.md at commit
  <hash>" by the independent statistician (or, if no spawn is affordable, cite this ruling's section 3 and say so).
- **DF4 (PROTOCOL section 2 secondary outcomes).** Add "C-intervention count (steps where C, not R*, blocked an action) per cell,
  controller and error mode" so readers can see whether C was exercised in scored cells (finding 2.6 caveat b). Added after G1 it
  would be exploratory.
- **DF5 (PROTOCOL `:143-144`).** Align with `heldout/README.md:21-22`: "the held-out days are computed only after G2, once; after
  G1 only the generator unlock may be written."
- **DF6 (PROTOCOL section 8).** Add an MPC contingency, ordered and fixed now: re-project the budget as soon as C, the forecast-free
  shield and the MILP MPC are built and V19d timing is measured (before any scored run, not only after 10% of training jobs); if the
  projection exceeds the cap, cut (4) = MPC on the first 50 + 50 days (classifier and G_MPC stay, intervals widen), cut (5) = drop the
  extra MPC `worst`/`bang` Q1 modes. Statistician to confirm the choice.
Recommended (same commit):
- **DF7.** `PROTOCOL.md:7`: replace "Lead feasibility sign-off ... **pending**" with a pointer to `experiments/FEASIBILITY.md` and
  its verdict. `PROTOCOL.md:16`: quote the G0 note in full (add the dropped parenthetical) or drop the word "verbatim".
- **DF8.** Packet header: record the push time of the protocol commit; set "Budget used" from labcheck (8/12 before this review's
  line is committed, 9/12 after only if a ninth spawn is logged; reconcile). Fill "Charter steward verdict" with this verdict and
  conditions 1-9 below. Ask the project-coordinator to set `BUDGET.md:2` to "Class: note · Limit: 12" and refresh `STATE.md:3-5`.
- **DF9.** `PROTOCOL.md:275-276`: V12 break threshold 1e-9 kWh -> 1e-6 kWh (τ_A), or label V12 "instrument check, not the Q2 decision".
- **DF10.** Mark the Hussain AMBER (`ALERTS.md:5`) and the statistician AMBER (`ALERTS.md:7`) resolved with pointers
  (`G0_addendum_hussain.md`; this ruling section 3), in whatever form the coordinator uses, so G2 does not inherit stale alerts.

## 9. Conditions for the author's approval note (numbered, checkable later)
1. The note states D1-D5 as decided (adopted option or the flip) in the author's own words; if run by the Director for the author,
   it quotes the author's message verbatim and says so. Any flipped decision is edited into PROTOCOL.md, committed and pushed before
   approval; after that, every printed "Alternative:" in section 9 reads as not adopted.
2. The note explicitly accepts the narrowing of G0 refutation clause 3 (finding G-1): tested at the six eligible cells only, not at
   ε = 92 kW and not at κ = 0.5, or records the author's alternative.
3. The paper states, next to the results: the certified-episode definition used for Q1; that clause 3 was not tested at the
   realistic ε = 92 kW and why; that κ = 1.0 support is structural (forecast-free certification impossible); and that a naive
   forecaster keeps whole days inside ε on 0-2% of calibration days. The abstract carries the Q3 overall decision, not a chosen cell.
4. Before any evaluation-day run: C, the forecast-free shield and the robust MPC are implemented, V1-V26 pass (results in
   `results/validation.json`), and the scored-run commit is tagged with file hashes. If building any of them changes a rule written
   in PROTOCOL.md (including the textual definition of C at `:26-28`), that is a dated deviation entered before the scored run.
5. No seeds, days or cells are added after any evaluation result is seen (`PROTOCOL.md:336`); `PILOT.md:63`'s "add seeds 6-10"
   suggestion is void.
6. The paper does not say "proved", "provably" or "guaranteed" about (R*, C) unless a written proof is in `theory/` and checked
   (theory-lead or the outside expert reader) before G3. Otherwise soundness is stated as "no counterexample in [n] certified
   episodes over [m] days, inside ε, in synthetic simulation".
7. Before the G2 go/no-go, the venue-strategist re-screens `venue.md` against the approved question and class (G0 condition 7).
8. Before any scored run, `analysis/POWER.md` carries the adopted-design note and the statistician's countersign (DF3).
9. G0 conditions 5, 6 and 9 remain open and are checked at G3 and G4 (AI disclosure in every version; exact prior-work wording;
   "simulation only" and "synthetic" in the abstract, every caption and every fuel number).

## VERDICT: APPROVE-FOR-HUMAN with conditions
No Charter item is broken. The protocol is complete, committed and pushed before any scored result; the held-out set is defined by
generator and seeds, refused by code and absent from every commit; the question is verbatim; F1-F13 are really applied; G0
conditions 1-4 are met, 5, 6 and 9 carry to G3/G4, 7 is not yet done and 8 is half done. The POWER.md 100-day text does not block
(section 6). The approval is advisable only after DF1-DF6 are made, because they change text that becomes append-only at G1: the
claim templates must obey the protocol's own "simulated and synthetic" rule (Charter 2 and 9), and the author must see, in the
packet, that clause 3 of the question he approved is being narrowed where it would most likely fire (Charter 3). If the Director
cannot make DF1-DF6 before the author decides, treat this verdict as RETURN for those six items only.
