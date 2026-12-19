# Independent derivation check: soundness and minimality of (R*, C)
Checker: charter steward acting as independent derivation checker (did not write `theory/proof.md`, `proof.tex` or
`check_proof.py`). Date 2026-12-19. Repo HEAD `825dc83`. No commits. Scratch scripts live outside the repo (`/tmp/indep/`).
Their numeric searches use development seeds 0-199 and 210-299 only. Scored files were read only for the impact check in section 4.

Code checked against (SHA-256 prefixes, recomputed this task; identical to the header of `proof.md`): `plant.py a6855d40a31941d5`,
`reserve.py c418eccdb02ca427`, `metrics.py 5c3b0933b4778b3f`, `scenario.py 14b36237668bc60b`, `env.py 4577263020cde6a8`. I also read
`controllers.py` (`KindShielded`, `FallbackController`), `mpc.py` (`act`, l.94-118), `experiments/rl_eval.py` (`PolicyController`),
the shield call sites in `experiments/scored.py`, and `analysis/analyse.py` `q1`.

## Verdict
- **Proposition 2 (minimality w.r.t. F): CORRECT.** I re-derived every step, and my own search confirms it (section 3).
- **Theorem 2 / Proposition 1 (soundness): CORRECT for the shield as specified,** where a forced step applies exactly F. The
  mathematics holds under A1-A6.
- **Theorem 2 as stated for the code ("for any inner policy ... as the code stands") is FALSE, by a tolerance-sized margin.**
  `shield_action` de-duplicates candidates after rounding to 9 decimals (`reserve.py:129-131`). An inner action within 5e-10 of
  F therefore takes F's place: F is never tried, and on a forced step the near-F action is applied. I built a counterexample
  inside A1-A6 (section 2, gap G1).
- **Scored results are not affected.** A = 0 exactly on every certified (R*, C)-shielded scored episode at both stages
  (section 4). Section 4 also explains why the scored controllers cannot reach the gap in practice.
- **The paper may present "Proposition 1 (soundness in the simulation model)" and "Proposition 2 (minimality)" with
  "Proof (sketch)",** scoped to the simulation model and to the shield as specified, with the implementation note in section 5.
  With those changes, G1 charter condition 6 is met for these two propositions: a written proof exists in `theory/` and an
  independent checker has re-derived it.

## 1. Step-by-step check (each step re-derived from the code; "checked" means I re-did the algebra)
| Step | Claim | Status | Note / evidence |
|---|---|---|---|
| Model | Next state depends on (pv, load) only through x = load - pv; the next generator state depends only on (o, q, cmd) | checked | `plant.py:9-25, 44-47`. The shield evaluates the same net load via (pv=0, load=u) or (pv=-u, load=0) (`reserve.py:132-133`). |
| F offsets | F from z is available at relative steps k >= rho(z), with rho = q if on, d if off; `g_fb` matches g^F | checked | Commanding on from off sets rem = d, and rem is decremented after each step (`plant.py:11-12, 44-45`). `g_fb` at `reserve.py:126`. The next-state offset `o["rem"] if o["gen_on"] else d` (`:134`) equals rho(z'). |
| A1 | x <= u from certified (i) | checked, small gap G2 | (i) allows abs(e) <= eps + 1e-12 (`metrics.py:268`), so only x <= u + 1e-12 kW holds. The `worst` mode also gives x - u of order 1e-14 from rounding. The effect is below 3e-11 kWh per day, but it is missing from the tolerance accounting. |
| A2, A4, A6 | Fixed array u; C on; H = 288 = T in every scored shield | checked | `KindShielded` passes H=None, so `shield_for` uses `p.horizon` (`env.py:25-29`). MPC calls `shield_action(..., H=p.horizon)` (`mpc.py:114`). Scored constructors: `scored.py:92-113`. In-loop policies are evaluated through `KindShielded(..., "rstar")`. |
| A4 "last candidate is F" | A forced step applies F | **does not hold in the code**: G1 | `reserve.py:129-131, 141-142`: if an earlier candidate's rounded key equals F's, F is skipped, and `last` is that earlier near-F action. |
| A5 | Certified (ii) gives A5 | checked | `metrics.py:269-274`: offset d, window H, every t in [0, n). |
| Lemma 0 | Monotonicity, 1-Lipschitz, telescoping inequality | checked | Discharge: un = [N - cap]^+ with cap independent of x; s' = s - p_dis dt/eta_d has slope 0 or 1 in s; the telescoping step is an equality. Charge: un = 0 and s' has slope 0 or 1. Continuous at N = 0 (`plant.py:27-43`). |
| Lemma 1 | Recursion = max-prefix form when feasible | checked | With v_k = r_k - s_min this is the Lindley recursion; unrolling gives the max prefix. `reserve.py:88-92` sets the flag only on an upper clip, so "feasible" means r_{k+1} + c_k <= s_max at every k. Mine: max difference 4.0e-13 kWh on 661 feasible windows. |
| Lemma 2 | F from s_0 >= r_0 keeps s_k >= r_k and sheds only the power floor; deficit delta gives at most eta_d delta excess | checked | D > 0 case: avail >= min(D, P_inv) >= min(N, P_inv). D <= 0 case: r_{k+1} <= r_k + abs(c_k) because there is no upper clip. The delta part: compare with F from max(s_0, r_0), keep the order s_k <= s_bar_k, telescope with Lemma 0. Mine: max excess over the floor 8.7e-14 kWh. |
| Lemma 4 (K_t) | C keeps the invariant | checked | `commitment_ok` (`reserve.py:96-113`) reduces exactly to: reject iff some j in 1..m with j >= rho(z_t) has u_{t+j} > P_inv + 1e-9. Because P_g > 0, the j < rho(z_t) branch never rejects (fb = u). m = rho(z_{t+1}). An F step shrinks the range. K_0 is empty. |
| Lemma 5 | Lower envelope nu_t | checked | Generator unavailable before d from (soc0, off, 0); the battery is capped at P_inv. |
| Lemma 6 | A5 makes every next-state window the shield evaluates feasible | checked | The recursion is monotone in the terminal value and in c_k, and c_k is monotone in rho. By induction from the terminal index, the longer recursion's values dominate the shorter one's, so a clip in the shorter forces a clip in the longer. Array length: `scenario.py:52` (two days) covers t + H. |
| Thm 1 (a) | Before t*, the controller equals F0 | holds only if forced steps apply exactly F (G1) | Mine: under a near-F inner policy, the state drifts up to 3.2e-9 kWh from F0 before t*. |
| Thm 1 (b) | Admitted step: un <= nu_t + 2e-9 kW | checked | g_b <= g^F(z_t). When U0 > 0 the discharge branch applies and cap_b does not depend on x, so un_b(x) <= [x - g^F - P_inv]^+ + 1e-9. Then either t >= d, or K_t applies at k = t. |
| Thm 1 (c) | Non-stale forced step | holds for exact F (G1) | Window feasibility via Lemma 6. The trajectory from t0+1 to t is F. Notation: "sum of e_t <= eta_d 1e-9 kWh" should read "sum of e_t dt" (G3). |
| Summation | U^C - U^F0 <= sum over steps from t* of (un - nu) dt | checked | Uses Lemma 5 on F0. A uses F0 from the same soc0 and the same truth (`metrics.py:252-258`; `jobs.evaluate_rows` uses 0.8 x capacity for both). |
| Thm 2 | No stale step when H >= T; A <= 3.2e-7 kWh | algebra checked; holds for exact F | 288 x (2e-9/12 + 0.95e-9) = 3.2e-7 kWh. Not valid for the code without A7 (G1). |
| Cor 2b | Conditions (iii) and (iv) are not needed | checked | Before t*, the controller is F0, so it adds nothing to A. My search included starts at s_min + 1 kWh. |
| Prop 2 | From R* - delta, at least eta_d delta extra | checked | Pick j* at the max prefix: W_need - C_need = r_0 - s_min; actual credits <= C_need; s_{j*} >= s_min. Undelivered draw is eta_d (W_need - W_act) >= eta_d delta. Steps after j* only add, because un >= the floor everywhere and equals it from R*. The written proof leaves this last point implicit (G4). |

## 2. Gaps and errors
**G1 (error in the stated scope; implementation tolerance). The candidate de-duplication can replace F.**
- Code, `reserve.py:129-131`: `key = (on > 0.5, round(gf, 9), round(bc, 9))`; a repeated key is skipped.
- Take an inner proposal (1, 1 - 4.9e-10, 1 - 4.9e-10). Its levels 0-2 and F all share the key (True, 1.0, 1.0). If it fails the
  admission test (it can: g and the battery cap are low by up to 5e-10 x (P_g + P_inv), more than the 1e-9 slack), the shield
  returns it as "forced" (level 3). The plant then applies the near-F action, not F.
- Per-step and pre-t* deviations are of order 5e-10 x power. That is relative to plant size, while τ_A = 1e-6 kWh is absolute.
- MEASURED (`/tmp/indep/search.py`, 500 episodes, development seeds, 6 adversarial inner policies including near-F, d in
  {0, 1, 2, 6}, P_inv in {60, 90, 120}, κ in {0.5, 1.0, 1.2}, ε in {0, 13, 53} kW, 4 error modes, random soc0 including
  far below R*_0):
  - On 446 episodes satisfying (i) and (ii): max A = 3.7e-9 kWh (below τ_A).
  - Max per-step un - nu after t* = **4.4e-8 kW, above Theorem 2's 2e-9 kW bound**.
  - Max state drift from F0 before t* = 3.2e-9 kWh.
  - 1,460 forced steps applied an action that is not exactly F.
- **Counterexample inside A1-A6** (`/tmp/indep/nearf.py`):
  - Plant scaled 100x (load_peak 10,000 kW, PV 20,000 kWp, battery 40,000 kWh, P_inv 6,000 kW), κ 0.5, d 6, ε = 13% of
    peak, mode ar1, seed 28, soc0 = 0.8 x capacity.
  - The episode is certified (`certified_episode` returns True).
  - Inner policy NearF(4.9e-10) gives A = 4.04e-6 kWh > τ_A (U^C 348.51209152 vs U^F 348.51208748 kWh).
  - The same day with exact-F proposals gives A = 0.
  - At the default scale the worst I found was A = 1.41e-7 kWh (κ 0.3, P_inv 30 kW): below τ_A but already 0.44 of the
    3.2e-7 kWh budget.
- Fix in the proof: add **A7**: "every inner proposal with cmd on either equals F exactly in (g_frac, bcap), or differs from 1
  by more than 5e-10 in g_frac or in bcap". Equivalently, state the propositions for the shield as specified (exact F last) and
  add the implementation note in section 5.
- Fix in the code, for future versions only: always evaluate the exact `FALLBACK_ACTION` as the last candidate, de-duplicating
  on exact tuples. Changing the scored code now would be a dated deviation, and it is not needed for this paper (section 4).

**G2 (minor). A1 slack.** Certified (i) allows 1e-12 kW over the bound. Add this to the tolerance accounting. The effect is at
most T dt 1e-12 / eta_d, about 2.5e-11 kWh per day.

**G3 (notation).** Theorem 1 (c): "sum of e_t over each maximal forced run <= eta_d 1e-9 kWh" mixes kW and kWh. Write "sum of
e_t dt".

**G4 (exposition).** Proposition 2's written proof covers steps before j* only. Add one line: from R* the unserved power equals the
power floor at every step (Lemma 2), and from any start it is at least the floor (plant step), so the steps after j* only add.

**G5 (labelling hazard, not a proof error).** Stress-cell rows are built with `eps_check=False` (`jobs.evaluate_rows`), so their
`certified` flag means "(ii)-(iv) only". They carry certified=True with A > 0: up to 81.99 kWh, 1,163 rows (MEASURED from
`results/scored/*stress*`). `analysis/analyse.py` `q1` reads only `st.cells` and the Q1 controllers, and the stress cell is
analysed separately, so Q1 is not affected. Corollary 2a still holds only because of that separation. Rename the flag in stress
rows (for example `certified_ii_iv`), or state the separation in the paper and in `proof.md`.

**No gap found** in the min-load clip, efficiency asymmetry (I checked η_c 0.8 vs η_d 0.9), d = 0, starts below R*_0, or the C
invariant. My searches included adversarial inner policies that flicker the generator, run it at min load, keep it always off,
or shed greedily. I found 0 C-blocks in my own run, so C-exercising coverage comes from the theory-lead's T1 (13,121 C-blocks)
and V15. I re-derived Lemma 4 by hand instead.

## 3. Independent numeric checks (my scripts, not `check_proof.py`; development seeds only)
| Check | Result |
|---|---|
| Thm 2 per step and A, 500 episodes (`search.py`) | Exact-F behaviour: no excess. Near-F inner policy: G1 deviations as above; max A on (i)+(ii) 3.7e-9 kWh |
| G1 counterexample (`nearf.py`) | A = 4.04e-6 kWh > τ_A on a certified episode at 100x scale; 0 with exact F |
| Lemma 1 / 2 (`prop2.py`, 864 windows, κ {1.2, 1.0, 0.5, 0.2}, d {0, 1, 6}, P_inv {120, 60}, η_c {0.95, 0.8}, η_d 0.9) | Max recursion-prefix difference 4.0e-13 kWh; max excess of F from R* over the floor 8.7e-14 kWh |
| Prop 2 (same windows, delta = 1e-3 and random) | min extra / (η_d delta) = 0.999999999902 |
| Expected failure: infeasible windows | 203 of 203 show excess from a full battery (the proof correctly needs feasibility) |

## 4. Impact on the scored results (read-only; certified episodes in `results/scored*/*.json`)
A = 0 exactly on every certified episode of every (R*, C)-shielded controller, at both stages (MEASURED):
- RL post hoc: 115,472 (P3) and 115,056 (P4b) episodes.
- RL in-loop: 39,105 and 39,050.
- random + (R*, C): 247,335 and 246,700.
- robust MPC: 297 and 295.

The scored controllers cannot meaningfully reach G1:
- PPO actions are float32 clipped to [-1, 1], so g_frac and bcap are either exactly 1 or at most 1 - 2.98e-8, outside the
  5e-10 band.
- MPC proposes bcap = 1.0 exactly. Its g_frac is in the band only if the solver returns g0 within 6e-8 kW of P_g, and then the
  per-step deviation is below 6e-8 kW.
- Random proposals land in the band with probability about 5e-10 per step.

The Q1 result therefore stands. Q1 is an empirical check of the implementation, including this rounding path.

## 5. Required wording changes
**`theory/proof.tex` (paper text):**
1. Proposition 1, hypothesis (iii). Replace "the recursion for \Rs never clips at $s_{\max}$ at any step" with: "for every step $t$
   of the episode, the recursion for $\Rs(u_{t:t+H}, d)$ does not clip at $s_{\max}$".
2. Proposition 1, conclusion. Replace "afterwards its unserved power at every step is at most $\nu_t$" with: "afterwards its
   unserved power at every step is at most $\nu_t$ plus a numerical tolerance ($2\times10^{-9}$ kW in our implementation)".
   Insert before "for any inner policy": "with the candidate ladder of Sec. III, whose last candidate is exactly $F$,".
3. Add after the proof sketch, with every count taken from `numbers.tex` (no hand-typed numbers): "Implementation note: our code
   de-duplicates candidates after rounding to nine decimals, so an inner action within $5\times10^{-10}$ of $F$ can stand in for
   $F$ on a forced step. This is outside Proposition 1 and can add shortfall of order $10^{-9}$ of the plant's power. It cannot
   arise from the PPO policies' single-precision actions, and $A=0$ on every certified shielded episode at both stages
   ([n] episodes, macro from numbers.tex)."
4. Keep "Proof (sketch)" and the scope sentence at line 31. Add to that sentence: "and the result is about the algorithm as
   specified; Q1 checks the implementation".

**`theory/proof.md` (theory-lead to edit):**
5. §0 Theorem 2 bullet. Replace "**Q1 cannot fail on a certified episode for any (R*, C)-shielded controller, as the code
   stands.**" with: "**For the shield as specified (exact F as last candidate), Q1 cannot fail on a certified episode. The code's
   9-decimal candidate de-duplication can substitute a near-F action (A7, theory/REVIEW.md G1); this did not occur in any scored
   episode with an effect: A = 0 on all certified shielded episodes.**"
6. §2: add A7 as worded in G1. §4: Theorem 1 (a) "equal" becomes "equal under A7". §5 tolerance accounting: add the A1 slack
   (G2). Fix the e_t units (G3). Add the post-j* line to Proposition 2 (G4).
7. §6 item 10. Replace "No independent re-derivation" with "Independent re-derivation: theory/REVIEW.md (2026-12-19), one error
   of scope (G1) found and fixed in the text".

**Paper, everywhere:**
8. Allowed: "Proposition 1 (soundness in the simulation model)", "Proposition 2 (minimality with respect to the fallback)",
   "we prove", each within the stated hypotheses.
9. Still forbidden:
   - "provably safe" or "guaranteed" about real minigrids or outside hypotheses (i)-(iii);
   - any soundness claim for H < T, re-issued forecasts, the forecast-free shield or MPC optimality;
   - "minimal" without "with respect to the fallback";
   - "the code is proved correct".
10. Q1 stays as an implementation check of Proposition 1 (as `proof.md` §8 says), not as the evidence of soundness.

## Addendum 2026-12-19: check of the in-paper proofs (`paper/main.tex` Sec. III-C, commit 653909f)
Same checker. I compared every step against sections 1-2 above and against the code at the hashed commit. No new numeric runs:
each step is the one re-derived above.

| Paper item | Status | Note |
|---|---|---|
| Notation and admission test (tau_0 margins, exact-F ladder) | checked | Matches `reserve.py:126-142`, given the exact-F ladder (A7). The 1e-9 margins equal tau_0. |
| Prop. 1 statement: hypotheses (i)-(iii), "exactly F", "unserved power at most nu_t plus a numerical tolerance" | checked | Matches REVIEW.md section 5, items 1-2. |
| Bound A <= T(2 dt + eta_d) tau_0 < tau_A | checked | Admitted steps give at most 2 tau_0 dt each. Forced steps give at most tau_0 dt each plus eta_d tau_0 per forced run, and there are at most T runs. At tau_0 = 1e-9: 288 (2/12 + 0.95) 1e-9 = 3.2e-7 kWh < 1e-6 kWh. |
| Lemma 1 (plant) | checked | The last inequality is an equality in the discharge branch. In the charge branch the left side is 0 and the right side is >= 0 by the 1-Lipschitz property; the paper's proof does not say this (P4, optional). |
| Lemma 2 (fallback sufficiency) | checked | Same as section 1 above. |
| Lemma 3 (invariant of C) | checked; wording P3 | Rejection needs P_g > tau_0, not just P_g > 0: when u_{t+j} - P_inv - P_g > 0, `commitment_ok` rejects iff P_g > tau_0. The last sentence stops one step short of the conclusion. |
| Feasibility of next-state windows from (iii) | checked | Monotone in terminal value and c_k, and c_k is monotone in rho. This also covers the shorter H-1 window. |
| Prop. 1 proof (a) | checked | Valid under the exact-F ladder (A7). |
| Prop. 1 proof (b) | **error in a justification (P1)** | "Otherwise the battery delivers an amount independent of x" is false: under the true x the battery delivers min(x - g_b, cap_b), which depends on x. What is independent of x is the battery's power cap cap_b. The conclusion is correct. |
| Prop. 1 proof (c) | checked; gap P2 | The step from the worst case to the truth (s_{t0+1} under the true x_{t0} is at least its value under u_{t0}, by Lemma 1 and (i)) is used but not stated. |
| Prop. 2 proof | checked | Correct; matches section 1. The letter C for credits clashes with the condition C (P5, optional). |
| Scope paragraph and implementation note | checked | Matches REVIEW.md G1 and section 5. "Can exceed tau_A" and the 100x counterexample are stated. Max A on certified shielded episodes is 0 at both stages (`QoneMaxACert*` = 0). |

Required (P1). In the proof of Proposition 1 (b), replace
"Otherwise the battery delivers an amount independent of $x$, so $\mathrm{un}_t\le\pos{x_t-g^F(z_t)-P_{\mathrm{inv}}}+\tau_0$."
with
"Otherwise $u_t-g_b>P_{\mathrm{inv}}$, so under $x_t=u_t$ the battery delivers its full power cap $\bar p_b$, which does not depend on $x$, and the test gives $g_b+\bar p_b\ge g^F(z_t)+P_{\mathrm{inv}}-\tau_0$; hence $\mathrm{un}_t=\pos{x_t-g_b-\bar p_b}\le\pos{x_t-g^F(z_t)-P_{\mathrm{inv}}}+\tau_0$."

Recommended:
- P2: in (c), replace "Its test certified $s_{t_0+1}\ge\Rs-\tau_0$" with "Its test certified $s_{t_0+1}\ge\Rs-\tau_0$ under $x_{t_0}=u_{t_0}$, hence also under the true $x_{t_0}$ (Lemma~\ref{lem:plant} and (i)),".
- P3: in Lemma 3's proof, replace "because $P_g>0$ makes" with "because $P_g>\tau_0$ makes". Replace "lies below $t+\rho(z_t)$, where $K_t$ applies." with "lies in $[t,t+\rho(z_t))$, so $K_t$ forces $k<d$, outside the new range; hence $K_{t+1}$ holds."

Optional:
- P4: in Lemma 1's proof, add "; in the charge branch $\mathrm{un}=0$ on both sides".
- P5: in Prop. 2's proof, rename the credits from $C$ to $Q$.

**Verdict on the in-paper proofs:** correct as mathematics for the algorithm as specified. Once P1 is fixed, they are complete
proofs fit for the paper; P2 and P3 make them airtight.
