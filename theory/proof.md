# Soundness and minimality of the certificate (R*, C) as implemented

Owner: theory-lead · Written 2026-12-15 · Scope: the simulator model only (synthetic, discrete time, `experiments/sim`)
Code proved against (SHA-256 prefixes, commit `55aa891`): `plant.py a6855d40a31941d5`, `reserve.py c418eccdb02ca427`,
`metrics.py 5c3b0933b4778b3f`, `scenario.py 14b36237668bc60b`, `env.py 4577263020cde6a8`. If any of these change, this proof
must be re-checked (`python3 -I theory/check_proof.py`).
Check script: `theory/check_proof.py` (development seeds 0-199, 210-299 only); output `theory/check_proof_out.json`.
No scored result (`results/scored/`) was opened.

**Status: complete with stated assumptions (A1-A7), self-checked numerically and independently re-derived
(`theory/REVIEW.md`, 2026-12-19: one error of scope, G1, found and fixed in this text); no SymPy check (the argument is a
piecewise-linear case analysis, checked numerically instead).**

## 0. Summary of what holds

- **Theorem 1 (general form, any window H, any episode length).** Under A1-A5 and A7, for any inner policy, the (R*, C)-shielded
  controller (i) coincides with the fallback-from-t=0 (F0) until the shield first admits a candidate, (ii) at every admitted step
  has unserved power at most nu_t = [x_t - P_g 1(t >= d) - P_inv]^+ (the least any controller starting with the generator off can
  have), and (iii) at every forced-fallback step within H-1 steps of the last admitted step has unserved at most nu_t. Excess
  unserved energy can occur only on forced-fallback steps more than H-1 steps after the last admitted step ("stale" steps).
- **Theorem 2 (the scored setting: one-day episode, H = T = 288).** No step can be stale, so on every episode satisfying
  A1, A5 and A7, A = max(0, U^C - U^F) <= T (2e-9 kW dt + 1e-9 eta_d kWh) ~ 3.2e-7 kWh < tau_A = 1e-6 kWh. Every Q1-certified
  episode satisfies A1 and A5. **For the shield as specified (exact F as last candidate), Q1 cannot fail on a certified episode.
  The code's 9-decimal candidate de-duplication can substitute a near-F action (A7, theory/REVIEW.md G1); this did not occur in
  any scored episode with an effect: A = 0 on all certified shielded episodes.**
  Conditions (iii) soc0 >= R*_0 and (iv) "C satisfiable at t = 0" of the certified-episode definition are **not needed**.
- **Proposition 2 (minimality, Q2).** If the window's recursion is feasible and 0 < delta <= R* - soc_min, the fallback started
  from R* - delta under the worst admissible sequence x = u has at least eta_d delta more unserved energy than from R*. R* is the
  least initial energy at which F has no energy-limited shortfall under the bound. Every Q2-testable state breaks at the decision
  cut (extra >= 1.05 P_inv dt = 10.5 kWh at the defaults) and also at the descriptive cut 1e-3 kWh.
- **C covers the power-limited case** (Lemma 4): C keeps invariant K_t (every future step the current fallback cannot cover with
  the generator, at or after d, has u_k <= P_inv). Dropping C breaks soundness (EF1 reproduces V15: max A 29.97 kWh).
- **Does not hold / not covered:** windows shorter than the episode (H < T; EF3 shows real counterexamples), re-issued forecasts,
  errors outside the bound (EF2), and anything outside the simulator model. Necessity is with respect to F, not every controller.

## 1. Notation (code names in brackets)

Steps t = 0..T-1, dt = 1/12 h. State z_t = (s_t, o_t, q_t): stored energy [`soc`], generator commanded on [`gen_on`], remaining
start steps [`rem`]. True net load x_t = load_t - pv_t [`scn.net`]. Bound u_t = nhat_t + eps [`scn.ub`], one fixed array per
episode. P_g = kappa P_peak [`pg_max`] > 0, P_inv [`p_inv_kw`], s_min, s_max, eta_c, eta_d in (0, 1], start delay d.
Plant map z' = Phi(z, a, x) for an action a = (cmd, g_frac, bcap) [`plant_step`]; it depends on (pv, load) only through x, and
the next generator state (o', q') depends only on (o, q, cmd), not on x or s.
Fallback F: a = (1, 1, 1) [`FALLBACK_ACTION`]. Its generator-availability offset from z is rho(z) = q if o else d; its generator
output at the current step is g^F(z) = P_g if (o and q = 0) or (not o and d = 0), else 0 [`g_fb` in `shield_action`].
F0: F applied from t = 0 with z_0 = (soc0, off, 0) [`FallbackController` in `run_episode`]. Unserved power un_t (kW).
Lower envelope nu_t(x) = [x_t - P_g 1(t >= d) - P_inv]^+.
Reserve [`_c_series`, `reserve_required`] for a window u_0..u_{L-1} and offset rho: D_k = u_k - P_g 1(k >= rho);
c_k = min(D_k, P_inv) dt/eta_d if D_k > 0, else -min(-D_k, P_inv) eta_c dt; r_L = s_min,
r_k = min(s_max, max(s_min, r_{k+1} + c_k)); R* = r_0; the window is *feasible* if the upper clip never fires (flag false).
Shield at step t [`shield_action(p, s, o, q, u[t:], a, H)`]: tries candidates (a, a with bcap = 1, a with cmd = 1, F); candidate b
is *admitted* iff (R) its next state under x = u_t has s' >= R*(u[t+1 .. t+H-1], rho(z')) - 1e-9 and un_b(u_t) <=
[u_t - g^F(z_t) - P_inv]^+ + 1e-9, and (C) `commitment_ok`. If none is admitted, F is applied ("forced", level 3).

## 2. Assumptions (numbered; each tied to code or to the Q1 certified-episode definition in `metrics.certified_episode`)

- **A1 (bound, one-sided).** x_t <= u_t for every t in [0, T). Implied by certified condition (i) |e_t| <= eps, since
  x = nhat - e <= nhat + eps. Only this half of (i) is used.
- **A2 (fixed vintage).** The shield at every step reads the same array u (`scn.ub[t:]`). True in `env.py`/`metrics.py` for the
  R* shield. (Not true for the forecast-free shield, whose bound changes with n_{t-1}; it is outside this proof.)
- **A3 (plant).** `plant_step` as in `plant.py`: exact bus balance, battery with eta_c, eta_d, floor, ceiling and inverter limit,
  generator min load and delay d >= 0, command-off stops at once. P_g > 0. Episode starts with the generator off (`env.reset`).
- **A4 (shield as implemented).** `shield_action` with `use_c=True` (default; used by `KindShielded`, `shield_for`, the in-loop env
  and `mpc.py`), window H; the last candidate is F, so a forced step applies F.
- **A5 (feasibility).** For every t in [1, T): `reserve_required(u[t:], d, H)` is not infeasible. This is certified condition (ii)
  (which checks t in [0, T)).
- **A6 (window covers the episode).** H >= T. Scored setting: H = `horizon` = 288 = T (`n_days=1` in `run_episode`). Used only in
  Theorem 2.
- **A7 (no near-F proposal; implementation tolerance, `theory/REVIEW.md` G1).** Every inner proposal with cmd on either equals F
  exactly in (g_frac, bcap), or differs from 1 by more than 5e-10 in g_frac or in bcap. Reason: `shield_action` de-duplicates
  candidates on `(on > 0.5, round(gf, 9), round(bc, 9))` (`reserve.py:129-131`), so a proposal within 5e-10 of F shares F's key,
  F itself is never tried, and on a forced step that near-F action is applied instead of F (A4's "last candidate is F" then fails).
  Under A7, A4 holds as stated. Without A7 the independent checker built a certified counterexample at 100x plant scale (kappa 0.5,
  d 6, dev seed 28): A = 4.04e-6 kWh > tau_A (REVIEW.md section 2). Scored controllers cannot meaningfully reach the band
  (REVIEW.md section 4: float32 PPO actions are 1 exactly or <= 1 - 2.98e-8; MPC bcap = 1 exactly). Code fix for future versions:
  always evaluate the exact `FALLBACK_ACTION` last, de-duplicating on exact tuples.

## 3. Lemmas

**Lemma 0 (plant monotonicity and nonexpansiveness).** For fixed z's generator state and action: s' is non-increasing and un is
non-decreasing in x; s' is non-decreasing and 1-Lipschitz in s; un is non-increasing in s; and for s <= s_bar (same x, action),
(un(s) - un(s_bar)) dt <= eta_d [(s_bar - s) - (s_bar' - s')] (extra energy served this step is paid from the shrinking gap).
*Proof.* With N = x - g: if N > 0, p_dis = min(N, bcap P_inv, (s - s_min) eta_d/dt), un = N - p_dis, s' = s - p_dis dt/eta_d;
if N <= 0, s' = min(s + min(-N, P_inv) eta_c dt, s_max), un = 0. Each expression is monotone as stated; at N = 0 both branches
give s' = s, un = 0. For the last claim, un(s) - un(s_bar) = p_dis(s_bar) - p_dis(s) and p_dis dt/eta_d is exactly the energy
removed, so the extra served energy equals eta_d times the reduction of the gap; in the charge branch both sides are >= 0 = LHS.
Generator output g does not depend on x or s. QED. (Check L0: 50,000 random cases, 0 violations.)

**Lemma 1 (closed form = recursion when feasible).** If the window is feasible, r_0 = s_min + max_{0<=j<=L} sum_{k<j} c_k
(`reserve_prefix`). In general r_0 <= the prefix form. *Proof.* Without the upper clip, r_k = max(s_min, r_{k+1} + c_k) is the
Lindley recursion whose solution is the maximal suffix-from-k partial sum; unrolling from k = 0 gives the max-prefix form. The
upper clip only lowers values. QED. When the window is infeasible the prefix form is **not** sufficient (surplus above s_max is
not storable); the code uses the recursion and the feasibility flag. (Check L1: 4,000 dev windows + 4,000 synthetic, max
difference 1.3e-12 kWh when feasible; the forms differ on 791 infeasible dev windows.)

**Lemma 2 (fallback sufficiency).** Let a window u_0..u_{L-1} with offset rho be feasible, and let F start at step 0 from
(s_0, generator state with offset rho). For every x with x_k <= u_k: if s_0 >= r_0 then s_k >= r_k and
un_k = [x_k - g^F_k - P_inv]^+ for every k < L, where g^F_k = P_g 1(k >= rho). If only s_0 >= r_0 - delta, the total excess
sum_k (un_k - [x_k - g^F_k - P_inv]^+) dt <= eta_d delta.
*Proof (induction on k).* Feasible means r_{k+1} + c_k <= s_max, hence r_k >= r_{k+1} + c_k for all k. Assume s_k >= r_k.
Case D_k > 0: s_k - s_min >= r_{k+1} - s_min + c_k >= c_k = min(D_k, P_inv) dt/eta_d, so the available power
(s_k - s_min) eta_d/dt >= min(D_k, P_inv) >= min(x_k - g^F_k, P_inv) whenever x_k - g^F_k > 0. With bcap = 1 the battery then
delivers min(x_k - g^F_k, P_inv), so un_k = [x_k - g^F_k - P_inv]^+. Under x = u, s_{k+1} = s_k - c_k >= r_{k+1}; by Lemma 0,
any x_k <= u_k gives s_{k+1} at least that. Case D_k <= 0: under u, s_{k+1} = min(s_k + |c_k|, s_max) >= min(r_k + |c_k|, s_max)
>= r_{k+1} (as r_{k+1} <= r_k + |c_k| and r_{k+1} <= s_max); un_k = 0 since x_k - g^F_k <= D_k <= 0; Lemma 0 extends to x <= u.
For delta > 0 compare with F from s_bar_0 = max(s_0, r_0) <= s_max (r_0 <= s_max), which has zero excess; by Lemma 0's last
claim the extra served energy of s_bar over s telescopes to at most eta_d (s_bar_0 - s_0) <= eta_d delta. QED.
(Check L2: 1,572 feasible dev windows, all four error shapes, s_0 = R* exactly or above; max excess 1.1e-12 kW; invariant
s_k >= r_k never violated. Expected failure: from a FULL battery, all 428 infeasible windows show energy-limited shortfall.)

**Proposition 2 (minimality; Q2).** Under the hypotheses of Lemma 2 with x = u and 0 < delta <= r_0 - s_min, F from r_0 - delta has
total unserved energy at least eta_d delta larger than F from r_0.
*Proof.* Pick j* attaining the max in Lemma 1, so sum_{k<j*} c_k = r_0 - s_min. Over steps k < j*, let W_need = sum of the
draws c_k (D_k > 0) and C_need = sum of |c_k| (D_k <= 0); W_need - C_need = r_0 - s_min. Started from s = r_0 - delta, the actual
credits are <= C_need (ceiling and P_inv only cut charging) and s_{j*} >= s_min, so the actual draws W_act = s - s_{j*} + credits
<= s - s_min + C_need. The stored-energy shortfall W_need - W_act >= W_need - C_need - (s - s_min) = delta, i.e. at least
eta_d delta of delivered energy is not served beyond [D_k - P_inv]^+ on [0, j*). From r_0 the excess is zero (Lemma 2). Steps
after j* only add: from R* the unserved power equals the power floor [D_k - P_inv]^+ at every step (Lemma 2), and from any start it
is at least that floor (plant step), so the total difference is at least the difference on [0, j*). QED.
Consequences: R* is the least initial energy at which F under the worst admissible sequence has no energy-limited shortfall
(necessity w.r.t. F); any Q2 cut delta > tau_A/eta_d = 1.05e-6 kWh breaks every testable state (q2_day's `testable` = feasible and
R* - 1.05 E_step >= s_min). Prediction: Q2 survivors 0 at both stages, and the descriptive "largest non-breaking cut" is at most
about 1.05e-6 kWh. (Check L3: 1,566 cuts, min ratio extra/(eta_d delta) = 0.99999999975; 386 decision cuts, 0 survivors.)
*Not claimed:* that no controller other than F could avoid shortfall from below R*.

**Lemma 4 (C keeps the power invariant).** Define K_t: every k with max(t, d) <= k < min(T, t + rho(z_t)) has u_k <= P_inv + 1e-9.
Under A4 (and nothing else), K_t holds for all t in every episode.
*Proof.* K_0: rho(z_0) = d (generator off), so the range is empty. Step t -> t+1. If F is applied, rho(z_{t+1}) = rho(z_t) - 1
when rho(z_t) >= 1 and 0 otherwise (F keeps or starts the generator), so the new range is inside the old one. If an admitted
candidate b is applied, `commitment_ok` with m = rho(z_{t+1}) (m = d if b leaves the generator off: F from z_{t+1} is commanded at
t+1) and rem_now = rho(z_t) rejects b whenever some j in 1..m has u_{t+j} - P_inv > 1e-9 and j >= rho(z_t) (then
[u - P_inv]^+ > [u - P_inv - P_g]^+ + 1e-9 since P_g > 0). So every k = t+j in the new range with u_k > P_inv + 1e-9 lies in
[t, t + rho(z_t)), and K_t gives k < d. QED. (Check: K_t evaluated at every step of 1,141 shielded episodes, 0 violations.)

**Lemma 5 (lower envelope).** Any controller starting from (soc0, off, 0) has un_t >= nu_t(x_t) at every t. *Proof.* Its generator
can be available only from t >= d and delivers at most P_g; the battery delivers at most P_inv. QED. (Check L6: 200 episodes of
six adversarial inner policies, unshielded, 0 violations.)

**Lemma 6 (window monotonicity).** The recursion is monotone in the terminal value and in each c_k, and c_k is non-increasing as rho
decreases. Hence for rho' <= d the shield's next-state window u[t+1 .. t+H-1] (H-1 steps, offset rho') gives r' <= r and is
feasible whenever the length-H window u[t+1 .. t+H] with offset d is (a clip in the shorter recursion forces one in the longer).
So A5 makes every next-state reserve the shield evaluates at t in [0, T-1) feasible. QED. (Check L5: 2,436 pairs, 0 violations.)

## 4. Theorem 1 (general form) and proof

Let Adm be the set of admitted steps, t* = min Adm (t* = T if empty), and for t > t* let t0(t) = max{tau in Adm : tau < t}.
Call a forced step t > t* *stale* if t > t0(t) + H - 1.

**Theorem 1.** Assume A1-A5 and A7. For any inner policy (RL, random, MPC proposal, anything):
(a) for t < t*, the controller's state and un_t equal those of F0 (under A7);
(b) for t in Adm, un_t <= nu_t + 2e-9 kW;
(c) for forced, non-stale t > t*, un_t <= nu_t + 1e-9 kW + e_t (e_t in kW), with sum of e_t dt over each maximal forced run
<= eta_d 1e-9 kWh.
Hence U^C - U^{F0} <= sum over stale steps of (un_t - nu_t) dt + T (2e-9 kW dt + 1e-9 eta_d kWh).

*Proof.* (a) Both start from (soc0, off, 0) and apply F at every step before t* (A7 makes the forced action exactly F); Phi is
deterministic.
(b) Let b be admitted at t, with output g_b and battery cap cap_b = min(bcap P_inv, avail) <= P_inv. Then g_b <= g^F(z_t): b's
generator is available at t only under the same condition as F's ((o and q = 0) or (not o, cmd on, d = 0)) and then g_b <= P_g;
otherwise g_b = 0. Let U0 = [u_t - g^F(z_t) - P_inv]^+. If U0 = 0, the admission test gives un_b(u_t) <= 1e-9 and Lemma 0 (A1)
gives un_b(x_t) <= 1e-9 <= nu_t + 1e-9. If U0 > 0, then u_t - g_b >= u_t - g^F > P_inv > 0, so un_b(u_t) = u_t - g_b - cap_b and
the test gives g_b + cap_b >= g^F(z_t) + P_inv - 1e-9; hence un_b(x_t) <= [x_t - g^F(z_t) - P_inv]^+ + 1e-9. If g^F(z_t) = P_g,
the generator is available at t, so t >= d (Lemma 5's argument) and the bound is nu_t + 1e-9. If g^F(z_t) = 0, then rho(z_t) > 0,
so t lies in K_t's range; U0 > 0 means u_t > P_inv, so either u_t <= P_inv + 1e-9 (then un_b <= 2e-9) or t < d and the bound is
again nu_t + 1e-9. Note (b) uses neither the reserve nor A5: the reserve matters only for forced steps.
(c) Let t0 = t0(t). At t0 an admitted b gave, under x = u_{t0}, next energy >= R*(u[t0+1 .. t0+H-1], rho(z_{t0+1})) - 1e-9; the
true next energy is at least that (Lemma 0, A1) and the generator state is the same. That window is feasible (Lemma 6, A5; if
t0 + 1 = T there is nothing to prove). From t0+1 to t the controller applies F, so its trajectory is F from z_{t0+1}, and t lies in
the window because t is not stale. Lemma 2 (delta = 1e-9 kWh) gives un_t <= [x_t - g^F_t - P_inv]^+ + e_t with sum e_t dt <= eta_d 1e-9 kWh. If
g^F_t = P_g then t >= d and this is nu_t. If g^F_t = 0, t is in K_t's range, so t < d (bound = nu_t) or
u_t <= P_inv + 1e-9 (so x_t <= P_inv + 1e-9 and the term is <= 1e-9). 
Sum: U^C = sum_{t<t*} un^{F0}_t dt + sum_{t>=t*} un_t dt and, by Lemma 5 applied to F0,
U^{F0} >= sum_{t<t*} un^{F0}_t dt + sum_{t>=t*} nu_t dt. Subtract and use (b), (c). QED.

(Check T3: 510 episodes with H in {36, 72, 288} and 1- or 2-day episodes: (a), (b), (c) never violated; all 24 episodes with
A > tau_A had excess on stale steps, none without.)

## 5. Theorem 2 (the scored setting) and corollaries

**Theorem 2.** Assume A1-A7 (one-day episode, H = T = 288 as in every scored cell). Then no step is stale
(t0 + H - 1 >= T - 1), and for any inner policy A <= 288 (2e-9/12 + 0.95e-9) kWh < 3.2e-7 kWh < tau_A = 1e-6 kWh. Moreover
un_t <= nu_t + 2e-9 kW at every step t >= t*, and the controller equals F0 before t*.

**Corollary 2a (Q1).** Every Q1-certified episode ((i)-(iv) of `certified_episode`) satisfies A1 and A5, so under A7 no
(R*, C)-shielded controller (post-hoc RL, in-loop RL, random, robust MPC with the R* safety net: all call `shield_action` with C
on and H = `horizon`) can produce a certified episode with A > tau_A, at the hashes above. Without A7 the statement fails by a
tolerance-sized margin (REVIEW.md G1); in the scored runs A = 0 exactly on every certified shielded episode at both stages
(REVIEW.md section 4). Stress-cell rows carry `certified=True` with `eps_check=False` (condition (i) not checked; REVIEW.md G5);
they are analysed separately from Q1 (`analysis/analyse.py` skips them in `q1`), and the corollary holds only with that
separation.
**Corollary 2b.** Conditions (iii) and (iv) are not needed: the same bound holds on every one-day episode with (i) and (ii). With
(iv), t* = 0 (the fallback candidate is admitted at t = 0, so some candidate is). (Check T2: 445 episodes started strictly below
R*_0, 1,978 forced steps, A = 0 on all; before t* the controller matched F0 step by step.)

**Tolerance accounting.** The only slack is the code's: 1e-9 kW in the admission test, 1e-9 kWh in s' >= R* - 1e-9, 1e-9 kW in
`commitment_ok`; floating-point error measured at about 1e-12 kW. A1 slack (REVIEW.md G2): certified (i) admits |e| <= eps +
1e-12 kW (`metrics.py`), so only x <= u + 1e-12 kW holds (the `worst` mode adds rounding of order 1e-14 kW); this adds at most
T dt 1e-12 / eta_d ~ 2.5e-11 kWh per day. Total < 3.2e-7 kWh per one-day episode. (For T beyond about
900 steps the arithmetic bound would pass tau_A; irrelevant here.)

## 6. Gaps, stated plainly

1. **Receding-horizon end effect (does not hold in general).** The general theorem bounds A only by excess on stale steps. With a
   window shorter than the episode, real counterexamples exist: EF3 (H = 36, kappa 0.5/1.0, eps 0) gives A > tau_A on 30 of 80
   shielded runs, max 152.0 kWh. The scored setting (H = T) has no stale steps. With a two-day episode and H = 288 a stale step
   needs 287 consecutive forced steps after an admitted step; EF4 found none (480 runs) but this is not proved impossible.
2. **Feasibility (A5) is used, not shown necessary.** If a next-state reserve were clipped at s_max, the shield would admit a
   candidate whose next state is a full battery, and Lemma 2 no longer applies. EF5 (kappa 0.5, eps 53, days with an infeasible
   step) found no counterexample in 120 runs (40 days x 3 policies); the proof does not cover such days and Q1 excludes them.
3. **Min load: no gap.** The candidate's own step is evaluated by `plant_step` including the min-load clip, and later steps are
   covered by F at full power. MODEL_CARD.md's line "A policy that keeps the generator at minimum load is outside the claim" is
   over-cautious for (R*, C) as implemented (T1 includes a min-load inner policy, 0 violations).
4. **Efficiency asymmetry: no gap.** c_k charges draws at 1/eta_d and credits at eta_c; Lemma 2 is exact (equality of the energy
   update, not an inequality), so eta_c != eta_d is covered.
5. **Battery ceiling.** Handled by the recursion plus the feasibility flag. Eq. (2) of the paper (max-prefix form) equals R* only
   on feasible windows (Lemma 1); the prefix form alone is not sufficient when the ceiling would bind.
6. **Discretisation.** The result is about the discrete-time model with piecewise-constant 5-minute values. It says nothing about
   intra-step peaks, continuous time, or timestep convergence (not validated, PROTOCOL 6).
7. **Forecast model.** A2 (fixed vintage) is essential: with forecasts re-issued each step the bound array changes and the
   induction does not carry over. Only x <= u is used (one-sided).
8. **What A measures.** A is relative to F0. nu_t can be positive (net load above P_inv before d, or above P_inv + P_g): that
   shortfall is unavoidable and allowed. Nothing here bears on fuel, Q3, the forecast-free shield or MPC optimality.
9. **Necessity is with respect to F only** (Proposition 2). Whether some other controller could avoid shortfall from below R* is
   not proved (we expect not, as F maximises supply at every step; V16 checks U^F <= U^C empirically).
10. **Process gaps.** Independent re-derivation: theory/REVIEW.md (2026-12-19), one error of scope (G1) found and fixed in the
    text. No SymPy check: the steps are case analyses of piecewise-linear maps and were checked numerically,
    including expected-failure cases.

## 7. Check results (`python3 -I theory/check_proof.py`, 104 s, development seeds only; `theory/check_proof_out.json`)

| Check | What it tests | Result |
|---|---|---|
| L0 | Lemma 0 on 50,000 random plant steps (all kappa, d, eps, P_inv in {120, 90, 60}) | PASS, 0 violations; max telescoping excess 5.4e-14 kWh |
| L1 | Lemma 1 on 4,000 dev + 4,000 synthetic windows | PASS, max diff 1.3e-12 kWh when feasible; recursion never above prefix |
| L2 | Lemma 2 on 1,572 feasible dev windows, s_0 = R* or above, 4 error shapes | PASS, max excess 1.1e-12 kW |
| EF-L2 | infeasible windows, F from a full battery | broke as expected on 428/428 |
| L3 | Proposition 2 on 1,566 cuts (1e-3 kWh, random, 1.05 E_step) | PASS, min extra/(eta_d delta) 0.99999999975; 0/386 Q2 decision survivors |
| L5 | Lemma 6 on 2,436 window pairs | PASS, 0 violations |
| L6 | Lemma 5, 200 unshielded adversarial episodes | PASS, 0 violations |
| T1 | Theorem 2 per step and A: 1,500 episodes, 1,141 with (i)-(ii), 1,106 certified, 6 adversarial inner policies (random, never-on, rationing, min-load, flicker restarts, anti-C), 4 error modes, 71 (kappa, d, eps, P_inv) cells | PASS: 0 per-step violations, max A 0, K_t never violated; 13,121 C-blocks and 333 forced steps exercised |
| T2 | Corollary 2b, 445 episodes with soc0 < R*_0 | PASS, A = 0, 1,978 forced steps |
| T3 | Theorem 1 decomposition, H in {36, 72, 288}, 1-2 day episodes, 510 episodes | PASS: every A > tau_A (24) explained by stale-step excess |
| T1b | official path (`run_episode` + `KindShielded`, `FallbackController`) equals the checked loop | PASS, 0 mismatches in 40 |
| EF1 | drop C, P_inv 90 kW (V15 set-up), 80 certified episodes | broke as expected: 56 with A > tau_A, max 29.97 kWh (matches PROTOCOL's V15 figure); with C: 0 |
| EF2 | errors up to 2 eps | broke as expected: 235 runs with A > tau_A, max 129.6 kWh |
| EF3 | H = 36 < T | broke as expected: 30/80, max 152.0 kWh |
| EF4 | two-day episode, H = 288 | no counterexample in 480 runs (not covered by the proof) |
| EF5 | days with an infeasible R* step | no counterexample in 120 runs (not covered by the proof) |

## 8. Wording the paper may use (charter condition 6)

- Justified, with the scope words: **"Proposition 1 (soundness in the simulation model)"** stating Theorem 2's hypotheses
  (true net load at or below the fixed forecast bound at every step; a one-day window covering the episode; R* feasible at every
  step; the candidate ladder ending in exactly F) and conclusion (after its first admitted action the shielded controller's
  unserved power at each step is at most nu_t plus a numerical tolerance, and before it the controller is the fallback; so A = 0
  up to numerical tolerance), the implementation note on the rounding (A7), and **"Proposition 2 (minimality with respect to the
  fallback)"**
  with a proof sketch and a pointer to `theory/proof.md`. Text: `theory/proof.tex`.
- Charter condition 6 allows "proved" once a written proof in `theory/` is checked by the theory-lead or an outside reader before
  G3. This proof is written and checked by the theory-lead (numerically, with expected-failure cases) and independently
  re-derived (`theory/REVIEW.md`, 2026-12-19), whose one scope error (G1) is fixed here; condition 6 is met for these two
  propositions, within their hypotheses.
- Still forbidden: "guaranteed"/"provably safe" about real minigrids or about anything outside the stated hypotheses; any
  soundness claim for windows shorter than the episode, re-issued forecasts, the forecast-free shield or MPC optimality;
  "minimal" without "with respect to the fallback"; "the code is proved correct" (the result is about the algorithm as specified).
- Q1's empirical count becomes an implementation check of the proposition (for the algorithm as specified it cannot fail; the
  code can deviate only through the A7 rounding path or a bug); the paper should say
  so rather than present Q1 as the evidence of soundness. The sentence in Sec. III-B "we have no checked proof, and Q1 tests
  soundness empirically" and the Limitations sentence "Soundness rests on a monotonicity argument and an empirical search, not a
  checked proof" become out of date (paper-writer's files).
