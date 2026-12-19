# G3 red team and charter review: "A Closed-Form Reserve Certificate for Learned Minigrid Dispatch"
Charter steward acting as a hostile but fair L-CSS reviewer. 2026-12-19. Manuscript `paper/main.tex` and `paper/main.pdf` at
commit `0a13bcf`. I did not write the paper. No commits.

Read: `paper/main.tex` (all), `paper/main.pdf` (pdftotext), `paper/numbers.tex` (all macros used in the claims below, with `src`),
`paper/CLAIMS.md`, `analysis/RESULTS.md`, `analysis/out/fuel_curves_p3.csv`, `analysis/out/secondary_p3.csv`, `PROTOCOL.md`
(sections 1-2, 4, `## Deviations`), `.lab/ALERTS.md`, `.lab/gates.json` (G1 note), `G0_charter.md`, `G1_charter.md`,
`G0_addendum_hussain.md`, `G0_novelty.md` (N1-a), `threat_check.md`, `venue.md`, `theory/proof.md`, `theory/proof.tex`,
`theory/REVIEW.md`.

Measured here:
- `pdfinfo` reports 6 pages.
- The abstract is **197 words** (pdftotext; the L-CSS limit is 200, per `venue.md`).
- `audit/` is empty.
- `venue.md` was last committed on 2026-12-08 01:10 (`5511400`), before G0 was approved.

## VERDICT: READY with MUST fixes
The core claims are honest and match the evidence:
- Q1 and Q2 were supported at both stages.
- The abstract says plainly that RL saved no fuel against load following and that Q3 was decided by the frozen litre rule.
- The title admits the cost.
- The prior-work wording is exact.

Seven MUST items block G3, all text or process fixes; none needs a new experiment:
- The Q3 comparator is degenerate, and the paper does not say so.
- One disclosure sentence is false.
- One sentence on in-loop policies is a cherry-pick.
- The proof's implementation note understates the gap.
- "Minimal" appears without its qualifier.
- The AI-use statement is not accurate in scope.
- Citation verification and the venue re-screen, both required by the Charter and by G0/G1 conditions, have not been done.

## 1. Claims versus evidence
| Claim (location) | Evidence | Verdict |
|---|---|---|
| Q1: 0 of 401,912 / 400,806 certified episodes over 700 + 700 days (abstract, IV-A) | RESULTS.md Q1 lines; macros `QoneCertEpisodes*`, `QoneFailures*` | MATCH. IV-A says "check that the code implements the proposition, not independent evidence" (correct per REVIEW.md item 10). |
| Q2: 0 survivors of 9,508 / 9,176 (abstract, IV-B) | RESULTS.md; ALERTS 2026-12-17 | MATCH. ε-invariance disclosed in IV-B ("not a range of forecast errors"). The abstract does not say "6 (κ, d) settings": COULD-3. |
| "unshielded PPO policies saved no simulated fuel over load following ... give-back ratio undefined ... frozen litre rule" (abstract, IV-C) | S <= 0 at all 16 (κ, ε) cells, both stages (RESULTS.md) | MATCH. Satisfies the author's G2 approval note. |
| "(R*, C) burned less simulated fuel than a forecast-free rollout shield in all four pre-registered cells at both stages" (abstract) | Q3 family supported 4/4, both stages | MATCH in numbers, but **misleading by omission**: see attack A1 / MUST-1. The forecast-free shield kept the generator on all day. |
| "Certification cost little at small forecast error and removed the policies' load shedding" (abstract) | κ 1.2: R* 251 vs RL 249 L/day at ε 0; 254 vs 251 at ε 13; RL unserved 2.19 / 1.84 kWh/day, R* 0.00 (`fuel_curves_p3.csv`) | MATCH (relative to unshielded RL). Not stated anywhere: the shielded policy used **more** fuel than LF at every family cell (251 vs 246, 254 vs 247, 332 vs 237, 546 vs 227 L/day). See SHOULD-1. |
| "at the realistic error bound it more than doubled the policies' simulated fuel" (abstract) | 546 vs 258 L/day (ratio 2.12) | MATCH. |
| "Policies trained with (R*, C) in the loop used 239 and 238 L/day at the two lowest ε, point estimates below LF's" (IV-C) | `fuel_curves_p3.csv`: in-loop 238.9, 237.9 vs LF 246.4, 246.7; **at ε 53: in-loop 278.4 vs LF 237.2** (no in-loop at ε 92, cut 2) | **CHERRY-PICK**: the one favourable comparison is reported and the unfavourable ε 53 one is omitted. The sentence also has no "simulated". MUST-3. |
| "All deviations ... were made before any scored result was seen." (Deviations paragraph) | PROTOCOL Deviations, 2026-12-17: "analysis corrections made AFTER the P3 evaluation results were visible" | **FALSE**, and it contradicts the paragraph's own last sentence. Of the 2026-12-17 items, the paper discloses only the Q2 recount. It omits that the fuel-and-unserved-versus-ε figure (Fig. 3) and table were added after results, and that the MPC classifier relabelling and the Q5 chi-square columns came then too (the chi-square is flagged in IV-E). MUST-2. |
| "The observed differences exceed the pre-registered minimum detectable differences" (IV-C) | MDD 67.5-97.8 L/day; |ΔF| 105.8-440.9 L/day | MATCH (MDD pre-registered in DP3 sizing). |
| Conclusion: "it is sound and minimal in the simulation model ... it burned less fuel than a forecast-free shield. ... nearly free with good forecasts" | as above | "minimal" lacks "with respect to the fallback" (REVIEW.md item 9): MUST-5. "burned less fuel" lacks "simulated" and the degeneracy caveat: SHOULD-2. |
| Fallback at κ 1.0, descriptive (IV-C) | G1 condition 3 | MATCH: "forecast-free certification is impossible in this simulation". |
| Stress cell (IV-A) | `Stress*` macros | MATCH; labelled outside the guarantee. |

Q3 spin check:
- RL saved nothing against LF: said plainly in the abstract, in IV-C ("This does not show that certified learning saves fuel
  against LF") and in Limitations. **Pass.**
- Q3 decided by the litre rule: said plainly in the abstract and IV-C. **Pass.**
- The spin risk is elsewhere: the "win" over the forecast-free shield is presented as informative, but it is close to
  structural (attack A1).

## 2. Charter conditions
**G0 conditions** (`G0_charter.md:56-64`):
| # | Status | Evidence |
|---|---|---|
| 1 Hussain opened, R* as reuse | MET | Abstract "a direct generalisation of a published n-interval cut"; Intro bullet "not a new formula"; III-B reduction matches `G0_addendum_hussain.md` (κ = 0, ε = 0, unit efficiency, n-step window). |
| 2 Fallback, margin, ε, calibration in numbers | MET | Frozen at G1. |
| 3 Sources in refs | MET (labcheck 35 sources / 35 BibTeX). **Citation verification not done** (`audit/` empty): MUST-7. |
| 4 Pilot | MET | |
| 5 Human-only authors; AI disclosure in every version | Sole human author: MET. AI statement: **PARTIAL**. "Code, analysis and drafting were assisted by an AI model" omits literature search, venue screening, protocol drafting, the proof and its independent check, and the statistical review, all of which were AI-agent work in this repo. Charter item 6 requires an *accurate* disclosure. The Charter template line "The author designed the study, verified every result, citation and number" may be used only if it is true; the author must confirm. MUST-6. |
| 6 Exact prior-work wording | MET | Nekoei: "a power limit and an emergency reserve but no separate inverter limit" (II). The quote "hold irrespective of the precision of exogenous variable predictions" matches `G0_novelty.md:66` (N1-a). Looney: "their computed boundary is shown to be conservative" (II; necessity not claimed). Hussain: nominal forecasts, generators not credited, robust dispatch outside the cut (II), matching the addendum. No "undersized generators are common" (grep). |
| 7 Venue re-screen; live check before G3 | **NOT MET** | `venue.md` is unchanged since 2026-12-08 01:10 and still speaks to the original question; no live re-check recorded. MUST-7. |
| 8 STATE/BUDGET class | not re-checked here (coordinator file) | |
| 9 "Simulation only" / "synthetic" in abstract, captions, fuel numbers | MOSTLY MET | Abstract "In synthetic simulation only"; Figs. 1 and 3 and Table I say synthetic. Gaps: the in-loop sentence (MUST-3) and the conclusion's "burned less fuel" (SHOULD-2). The section context makes the rest acceptable. |

**G1 conditions** (`G1_charter.md` section 9):
| # | Status |
|---|---|
| 1 D1-D5 in the author's words | MET (`gates.json` G1 note quotes the author). |
| 2 Clause-3 narrowing accepted | MET (same note; family moved to κ 1.2, all four ε, including 92 kW). |
| 3 Certified-episode definition; κ 1.0 structural; whole-day coverage 0-2%; Q3 overall in the abstract | MET (IV-A rule; IV-C; IV Setup "only 0-2% of days"; abstract "all four pre-registered cells"). |
| 4 V-checks before scored runs; deviations dated | MET, with the disclosure error of MUST-2. |
| 5 No added seeds or days after results | MET (N = 700 fixed in DP3 sizing before scored runs). |
| 6 "Proved" only with a checked proof | MET with wording fixes: "proof sketches given", Proposition/Proof (sketch), REVIEW.md done. Remaining issues in section 3. |
| 7 Venue re-screen before G2 go/no-go | **NOT MET** (see G0-7). |
| 8 POWER.md adopted-design note | not re-checked here. |
| 9 G0 5, 6, 9 at G3 | see above. |

Charter item 5 (red team, citation verification before the manuscript gate; one outside expert reader per paper):
- This file is the red team.
- Citation verification is **missing** (MUST-7).
- The outside reader must be arranged before G4 (not G3).

## 3. Proof section versus `theory/proof.tex` and `theory/REVIEW.md`
| REVIEW.md requirement | Paper (III-C) | Status |
|---|---|---|
| Hypothesis (iii) per step, R*(u_{t:t+H}, d) | present | MET |
| "plus a numerical tolerance"; ladder "whose last candidate is exactly F" | present | MET |
| Implementation note: "can add shortfall of order 10^-9 of the plant's power"; "A = 0 on every certified shielded episode" | Paper: "numerically indistinguishable from F ... can add only a shortfall at the level of floating-point round-off" | **INACCURATE**. The rounding is 9 decimals, i.e. up to 5e-10 relative to plant power, which is far above double-precision round-off (about 1e-16). REVIEW.md G1 built a certified counterexample with A > τ_A at 100x scale. MUST-4. |
| "Q1 checks the implementation"; scope sentence | present | MET |
| "minimal" always "with respect to the fallback" | Prop. 2 title and abstract: yes. Conclusion: "sound and minimal in the simulation model" | **FAIL**: MUST-5 |
| No "provably safe", "guaranteed", "code is proved correct" | grep: none | MET |
| `proof.md` updated (A7, scope) | `theory/proof.md:10, 22-24, 68-72` | MET |

## 4. Novelty framing
- R* is consistently presented as a generalisation, not a new formula (abstract, Intro bullet 1, III-B, Related Work). This
  matches `G0_addendum_hussain.md` and `G0_novelty.md`.
- The contributions as listed match what was established: C as the power condition, with the V15 development finding as its
  motivation; propositions with sketches; a pre-registered comparison; Q5.
- Risk for the L-CSS prescreen: after the honest framing, the reader sees "reuse of a sequent-peak reserve plus a 1-line power
  condition, sound by monotonicity". The paper never says what the *control* contribution is relative to robust controlled
  invariance or backward reachability, which Eichelbeck et al. use. SHOULD-3 gives the sentence.

## 5. The five strongest reviewer objections
**A1. "Your forecast-free comparator is a strawman."** (Most damaging; not pre-empted.)
- At κ = 1.2 the forecast-free shield intervened on 66-75% of steps and started the generator exactly once per day, i.e. it
  kept the generator on all day (`secondary_p3.csv`: `starts` = 1.0 and `intervention_rate` 0.66-0.75 in all eight (ε, d) rows).
- It burned 652-695 L/day against LF's 227-247 (`fuel_curves_p3.csv`).
- Cause: the calibrated history bounds (N_max 120.71 kW > P_g 120 kW, r_max 125.6 kW/step) put the worst case at N_max from the
  next step on for the whole 24-h window (POWER.md section 2 says so).
- So the Q3 "win" is close to structural at κ 1.2 as well as at κ 1.0. Nekoei et al.'s actual 9-minute rollout was not
  compared: pre-registered exploratory E1 (PROTOCOL 5.8) is not reported.
- The paper says only "which is why (R*, C) wins every cell".
- Fix: MUST-1. Report E1 as "not run" if it was not run (SHOULD-4).

**A2. "Why learn at all? The certified policy is worse than the rule."**
- The shielded policies used more fuel than LF at every family cell; the in-loop policies beat LF only at ε <= 13 kW, untested.
- Pre-empted in part (Limitations; IV-C "does not show ..."), but the abstract and conclusion never say "worse than LF".
- Fix: SHOULD-1, plus MUST-3.

**A3. "Novelty: sequent-peak plus monotonicity is textbook; this is a robust invariant set computed by a scalar recursion."**
- Pre-empted in part by the honest reuse framing, which also invites the objection.
- Fix: SHOULD-3, stating the delta crisply: closed-form robust certificate with generator start delay and generator credit,
  the counterexample showing energy-only reserves fail under inverter limits, the power condition C, and an adversarial
  minimality result with respect to F, all at O(H + d) per decision (47 µs median vs 1,161 µs for the literal rollout).

**A4. "The premise is unrealistic, and the theorem needs a whole-day window."**
- The bound holds for a whole day on 0-2% of days with a naive forecaster.
- Fixed-vintage forecasts; H >= T (receding windows fail: the repo holds counterexamples).
- Pre-empted well (Setup, implementation note, Limitations). A reviewer may still call the guarantee vacuous in practice. The
  stress cell answers part of this.
- COULD-1: one sentence in the Conclusion that the theorem's main use is as a correctness target for the implementation and a
  bound on the price of certification, not an operational guarantee.

**A5. "L-CSS expects proofs; you give sketches pointing to a repository."**
- `venue.md` section 5 notes "main proofs must be in the paper" (UNVERIFIED rule; re-check live).
- Not pre-empted.
- SHOULD-5: if the live rule confirms it, move Lemma 2 (the induction) and the C invariant (Lemma 4) into the paper as a compact
  proof, buying space by cutting Fig. 1 (venue.md already suggests dropping the teaser if it costs more than a quarter page).
  Also cite the archived proof by DOI at G4.

Lesser points, pre-empted adequately:
- Q2 is ε-invariant (disclosed).
- The MPC is time-limited and on 20 unpaired days (disclosed).
- One synthetic plant (Limitations).
- The history rewrite (footnote).

## 6. Venue fit and format (against `venue.md`)
- 6 pages including references: MET (pdfinfo).
- IEEEtran journal mode, two-column: MET.
- Abstract 197 words (limit 200): MET, but tight. Any abstract fix must replace words, not add them; MUST-1 below is written as
  a replacement.
- Authors and affiliation on page 1, ORCID: MET (thanks footnote).
- AI disclosure in acknowledgments, naming the tool: MET in placement; content per MUST-6.
- Not anonymised: correct for L-CSS per venue.md.
- **Re-verify live before submission** (all cached or UNVERIFIED in venue.md):
  - the 6-page and 200-word limits;
  - the exact L-CSS template options;
  - whether complete proofs are required;
  - the current IEEE generative-AI disclosure wording (sections and tool to be named);
  - ORCID;
  - the prescreen criteria;
  - the preprint notice ("submitted to IEEE ...").

## 7. Fixes for the Director, prioritised
### MUST (block G3)
**MUST-1 (A1, abstract and IV-C).**
- Abstract: replace "by the frozen litre rule, $\cert$ burned less simulated fuel than a forecast-free rollout shield in all four
  pre-registered cells at both stages." with:
  "by the frozen litre rule, $\cert$ burned less simulated fuel than a forecast-free rollout shield, which with historical bounds
  kept the generator on all day, in all four pre-registered cells at both stages."
  This adds 10 words, so cut "(proof sketches given)" or shorten elsewhere to stay <= 200.
- IV-C: replace "which is why $\cert$ wins every cell." with:
  "because with the calibrated history bounds its worst case exceeds the generator's capacity over the whole window, so it
  started the generator once per day and kept it on (intervention rate \FfInterventionMin--\FfInterventionMax). The comparison
  therefore measures what forecasts are worth against a fully conservative forecast-free certificate, not against a tuned one;
  the short-window rollout of \cite{nekoei2025shielded} was not compared."
  New macros from `secondary_p*.csv` via `analyse.py`; no hand-typed numbers.

**MUST-2 (Deviations paragraph).** Replace "All deviations are dated in \texttt{PROTOCOL.md} and were made before any scored
result was seen." with:
"All deviations are dated in \texttt{PROTOCOL.md}. All but one were made before any scored result was seen; the exception, made
after the evaluation-stage results were visible and changing no decision rule, corrected the Q2 count, relabelled the
exploratory MPC classifier where $G$ is undefined, and added the fuel-and-unserved-energy view of Q3 (Fig.~\ref{fig:q3}) and the
chi-square sensitivity of Q5."
Then delete the now-redundant last sentence, or keep only its Q2 clause.

**MUST-3 (in-loop cherry-pick, IV-C).** Replace the in-loop sentence with:
"Policies trained with $\cert$ in the loop used \FuelInloopKHighEZeroEval, \FuelInloopKHighELowEval{} and
\FuelInloopKHighEMidEval\Lpd{} of simulated fuel at $\eps=\DesignEpsZero,\DesignEpsLow,\DesignEpsMid\kW$ against LF's
\FuelLfKHighEZeroEval, \FuelLfKHighELowEval{} and \FuelLfKHighEMidEval\Lpd: below LF at the two smallest bounds and above it at
the third (secondary, not tested; not trained at \DesignEpsReal\kW)."

**MUST-4 (implementation note, III-C).** Replace "an inner action numerically indistinguishable from $F$ can stand in for $F$ on
a forced step; this lies outside Proposition~\ref{prop:sound} and can add only a shortfall at the level of floating-point
round-off." with:
"an inner action within $5\times10^{-10}$ of $F$ in each input can stand in for $F$ on a forced step; this lies outside
Proposition~\ref{prop:sound} and can add shortfall of order $10^{-9}$ of the plant's power per step (the repository contains a
counterexample at a hundredfold plant scale)."
Keep "It cannot arise from the PPO policies' single-precision actions." Add, from macros: "No certified shielded episode had
$A>0$ at either stage."

**MUST-5 (conclusion).** Replace "it is sound and minimal in the simulation model" with "it is sound in the simulation model and
minimal with respect to the fallback".

**MUST-6 (AI-use statement).** Replace the Acknowledgment's first sentence with an accurate scope. The author must confirm every
clause before submission:
"AI assistants (Claude, Anthropic) were used for literature search, protocol and analysis planning, code, statistical analysis,
the proofs and their independent check, and drafting and editing of this letter, under the author's direction. The author
[designed the study and] checked the results, citations and numbers, and takes full responsibility for the content."
Keep a bracketed clause only if it is true. Re-check the IEEE policy wording live.

**MUST-7 (process, before the G3 decision).**
- (a) Citation verification by the citation-verifier, with zero missing: every reference opened and supporting its sentence.
  Include "default of the HOMER design tool and of many deployed controllers" (Intro): `\cite{homer2026dispatch,
  nair2026multiobjective,barley1995optimal}` must support "many deployed controllers" or the phrase goes. Also the Nekoei quote
  and the Looney "if and only if" quote, both checked against the opened papers.
- (b) Venue re-screen against the approved question (G0 condition 7, G1 condition 7), with a live check of the L-CSS author
  page (section 6 list).

### SHOULD
- **SHOULD-1 (A2).** Conclusion, after "and it burned less fuel than a forecast-free shield": add "; the certified policies still
  used more simulated fuel than the load-following rule at every pre-registered cell, though the rule shed load at the larger
  bounds."
- **SHOULD-2.** Conclusion: "it burned less fuel than a forecast-free shield" becomes "it burned less simulated fuel than a
  forecast-free shield that kept the generator on".
- **SHOULD-3 (A3), end of Related Work.** "In control terms, $\Rs$ is the scalar backward recursion of a robust
  controlled-invariant set for the fallback under a bounded disturbance; what is specific here is the generator start delay
  and capacity credit, the inverter-power condition $\mathcal{C}$ that an energy-only reserve misses, and minimality with
  respect to the fallback, at $O(H+d)$ per decision."
  Cite a standard robust-invariance reference (literature-scout to supply and verify; do not add from memory).
- **SHOULD-4.** Add to the Deviations paragraph: "The pre-registered exploratory short-window forecast-free shield (E1) was not
  run." (If it was run, report it.)
- **SHOULD-5 (A5).** If the live L-CSS rule requires full proofs, move Lemma 2 and the C invariant into the paper in compact
  form and drop or shrink Fig. 1.

### COULD
- **COULD-1 (A4), Conclusion.** "The propositions serve as a correctness target for the implementation and price the
  certificate; they are not an operational guarantee under realistic forecasts."
- **COULD-2.** Fig. 1 caption: "Above $\Rs$ the inner controller acts freely" becomes "Above $\Rs$, and when $\mathcal{C}$ holds,
  the inner controller's action is applied" (the current-step test and C also bind).
- **COULD-3.** Abstract Q2 clause: add "in six $(\kappa,d)$ settings" if words allow.
- **COULD-4.** Note in Limitations that the forecast-free comparator uses calibrated history bounds with no tuning.

## Alerts raised
One AMBER line in `.lab/ALERTS.md`: the forecast-free comparator degenerates to the generator being on all day, the paper does
not disclose it, and one disclosure sentence is false.
