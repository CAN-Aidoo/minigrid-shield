# G3 Manuscript: A Closed-Form Reserve Certificate for Learned Minigrid Dispatch
Date: 2026-12-19   Class: note (IEEE L-CSS letter, 6 pages incl. references)   Budget: 12/12 (agents resumed, none new)
Decision requested: **approve G3** (manuscript content final, conditional on the author items below), or return with changes.
Commit: 27e24f2 (see git log for the packet commit)
Read first: this file, `paper/main.pdf`, `.lab/gates/G3_redteam.md`, `theory/REVIEW.md` (last section), `audit/CITATIONS.md`.

## State
- 6 pages incl. references (IEEEtran conference stand-in; the real `ieeeconf.cls` is not available in the workspace).
- Abstract about 192 words (limit 200). labcheck 0 errors, 0 warnings. Every result number is a generated macro (numbers.tex).
- Red team: all 7 MUST items satisfied (comparator disclosure, deviation timing, in-loop numbers, rounding note, minimality
  wording, accurate AI-use statement, citation verification + venue re-screen). SHOULD-1/2/4 applied; SHOULD-3 (robust
  invariance reference) and COULD items not applied.
- Proofs: full compact proofs of Proposition 1 (soundness in the simulation model) and Proposition 2 (minimality with respect
  to the fallback) are in the paper; independently checked; required fix P1 and recommended P2-P3 applied.
- Citations: 32 supported, 8 partial (wording now matches the sources), 0 unsupported.
- AI-use: accurate statement in the Acknowledgment ("chose the topic and approved the research question"); Claude cited in
  the references; page-1 footnote says text in all sections was drafted with its assistance.

## Conditions the author must meet before submission (G4)
1. Complete `paper/AUTHOR_CHECKS.md` yourself (re-derive both propositions; verify citations, incl. HOMER/Barley/Klemes quotes
   and Hussain Eq. (12)-(13)). The Acknowledgment's "reviewed the results, proofs and citations" is true only after this.
2. Put the official `ieeeconf.cls` (IEEE L-CSS / PaperPlaza author kit) into `paper/`, recompile, confirm <= 6 pages.
3. Outside expert reader (Charter item 5) before G4.
4. Archive the repository with a DOI (Zenodo) before submission; L-CSS does not accept GitHub as the external host.
5. Re-check the L-CSS author page live on the day of submission (limits, AI-disclosure wording, ORCID, preprint notice).

## Commands
- Approve: `/canlabs-research-os:lab-gate approve G3 <conditions>`
- Return: `/canlabs-research-os:lab-gate reject G3 <changes>`
