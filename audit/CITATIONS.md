# Citation audit of paper/main.tex (citation-verifier, G3 MUST-7a)
Date 2026-12-19. 40 (sentence, key) rows in `audit/citations.csv`: **SUPPORTED 32, PARTIAL 8, UNSUPPORTED 0, NOT-REACHED 0.**
Sources were opened this session through alphaXiv full text (Nekoei, Nair, Guo, Eichelbeck x2, Liu, Dalal, Achiam, Markgraf, Looney, PPO) or WebFetch (HOMER, Barley, Klemes, JMLR, Springer, JOSS, engrXiv, HiGHS README). WebFetch results are tool excerpts, not raw pages. No commits.

## Fixes needed (exact replacement text)
**F1, lines 63-64 (HOMER claim; PARTIAL, important).** The HOMER page does not say load following is the default ("It's hard to know a priori which of the two strategies will be optimal") and says nothing about deployed controllers. Barley calls load following a classical "zero-charge" strategy, not a default. Only Nair asserts, without a reference, "the load-following logic of most deployed off-grid controllers and of HOMER Pro's default strategy". Replace
"load following is the default of the HOMER design tool and of many deployed controllers \cite{homer2026dispatch,nair2026multiobjective,barley1995optimal}"
with
"load following, in which the generator serves only the load and never charges the battery, is a classical strategy \cite{homer2026dispatch,barley1995optimal}, described as the logic of most deployed off-grid controllers and of HOMER Pro's default strategy \cite{nair2026multiobjective}; a rule-based heuristic described as deployed is the baseline of \cite{nekoei2025shielded}".
**F2, line 64 (Guo; PARTIAL).** Guo's rule-based baselines are grid-connected and price-agnostic, and on one site RL cost more. Replace "can outperform such rules in simulation" with "can outperform rule-based baselines in simulation".
**F3, line 71 (Nekoei; PARTIAL).** The paper says "fuel gensets", never diesel, and only the recovery shield ignores forecasts (the agent sees 7.5 h forecasts). Replace
"certify a learned wind--battery--diesel dispatcher with a digital-twin rollout under historical extremes, without forecasts"
with
"shield a learned wind--battery--genset dispatcher; their recovery shield is a digital-twin rollout under historical extremes that does not use forecasts".
**F4, lines 93-94 (Nekoei; PARTIAL).** Replace "the shield is a rollout, not a closed form" with "the recovery shield is a rollout, not a closed form".
**F5, line 98 (CommonPower; PARTIAL).** CommonPower has a built-in conventional-generator entity. Replace "neither models diesel fuel" with "neither case study includes a diesel generator or fuel use".
**F6, line 105 (optional).** Source sentence is capitalised: write ``[a] state is viable if and only if its battery energy meets or exceeds''.
**F7, line 128 (Hussain Eq. 12; PARTIAL).** Eq. (12)'s content and number rest on `G0_addendum_hussain.md`; the PDF text (/tmp/hus/h.txt) was gone and I could not re-open it. Eq. (13) is confirmed by Looney p.21. Someone with the PDF should recheck "Eq. (12)" before submission.
**F8, line ~204 (pvlib; PARTIAL, optional).** The JOSS opening fragment supports the package, not "clear-sky" specifically. No text change needed; optionally write "pvlib \cite{holmgren2018pvlib} (clear-sky model)".

## Special checks
- Nekoei: 600 kW battery power limit and 5% emergency SoC reserve confirmed (Sec 4.2); "inverter" absent from pages read and from the scout's keyword search; 9-minute rollout, worst-case historical extremes and rates, and "forecasts not used" (recovery shield only) confirmed (Sec 4.3); SAC confirmed (Sec 5.1); quoted phrase is a verbatim substring.
- Looney "if and only if": exact by definition (Def. 2, eq. 7); computed boundary is only conservative (Prop. 2, eq. 14b); the paper's text matches both.
- Hussain Eq. 13: confirmed second-hand via Looney p.21-22 and the addendum; PDF not re-opened.
- Klemes: supports mass-curve/sequent-peak sizing; "largest cumulative deficit" is not his wording (same concept). Excerpts only.
- Tool refs: PPO full text; SB3 JMLR page; HiGHS via README (article abstract never names HiGHS); pvlib see F8.
- Aidoo P5/P7: abstract pages only, supported.
