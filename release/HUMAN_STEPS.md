# Publishing steps for the author (Clement Aidoo)
Agents prepared everything; only you publish. Do the steps in this order. Menu names can change slightly on each site; if a button
is not where described, look for the nearest equivalent and note it for the Director.

## (a) Official L-CSS template and the 6-page check
1. Open the IEEE CSS "Information for Authors" page for IEEE Control Systems Letters (ieeecss.org, Publications, L-CSS) and the
   L-CSS submission site (PaperPlaza). Download the conference author kit that contains `ieeeconf.cls`.
2. Copy `ieeeconf.cls` into `paper/` (next to `main.tex`). Do not change anything in `main.tex`: it loads `ieeeconf` automatically
   when the file is present.
3. In a terminal: `cd paper && pdflatex main && bibtex main && pdflatex main && pdflatex main`.
4. Open `paper/main.pdf` and confirm: 6 pages or fewer including references; no page numbers, headers or footers; abstract on
   page 1. Run `pdfinfo main.pdf | grep Pages`.
5. If it is longer than 6 pages, stop and tell the Director the page count (text will be cut; limits are never changed).
6. Commit `paper/ieeeconf.cls`? Only if its licence allows redistribution; otherwise keep it local and add it to `.gitignore`.

## (b) Outside expert reader (Charter item 5)
1. Choose one person with control or power-systems expertise who did not work on the paper (for example a lecturer or a researcher
   you know). Ask for permission to name them in the acknowledgments.
2. Send them `paper/main.pdf` and `paper/extended/main_ext.pdf` with one question: "What is the weakest claim, and is anything
   wrong?" Give them about one week.
3. Paste their comments into a new file `release/OUTSIDE_READER.md` and tell the Director; each comment gets a written response
   (and a fix if needed) before G4.

## (c) Zenodo archive and code DOI
1. Go to https://zenodo.org and choose "Log in", then "Log in with GitHub"; authorise Zenodo.
2. In Zenodo, open your account menu, then "GitHub". Find `CAN-Aidoo/minigrid-shield` in the list and switch it ON. (If the
   repository is not listed, click "Sync now".)
3. Make sure the repository on GitHub is public and that `.zenodo.json` is in the root of the commit you will release.
4. On GitHub, open the repository, click "Releases", then "Draft a new release". Tag: `v1.0.0` (create it on the latest
   `main` commit). Title: `v1.0.0`. Description: paste the contents of `release/RELEASE_NOTES.md`. Click "Publish release".
5. Wait a few minutes, then return to Zenodo, "GitHub" page: the release appears with a DOI badge. Open the record and check title,
   creator (with ORCID), version 1.0.0 and licence. Copy the **version DOI** and the **concept DOI** (the "Cite all versions" DOI).

## (d) Preprint (TechRxiv or arXiv)
- Package: `release/arxiv/minigrid-shield-extended-arxiv.tar.gz`; metadata and plain-text abstract: `release/PREPRINT.md`.
- **arXiv:** log in at https://arxiv.org, click "Start new submission", licence CC BY 4.0, primary category eess.SY, cross-list
  cs.LG. Upload the tarball (do not unpack it); arXiv compiles it with pdflatex using the included `main_ext.bbl`. Check the
  preview PDF page by page (16 pages, figures present). Paste title, authors, abstract and the comments line from `PREPRINT.md`.
  A first submission in eess.SY may require an **endorsement** from an established author in that category; arXiv tells you after
  upload. If you cannot get one, use TechRxiv.
- **TechRxiv (alternative, IEEE-run):** log in at https://www.techrxiv.org with an IEEE account, click "Submit", upload the PDF
  `paper/extended/main_ext.pdf`, choose licence CC BY 4.0, fill the metadata from `PREPRINT.md`, and link the code repository.
- Copy the arXiv identifier or TechRxiv DOI when it is issued.

## (e) IEEE Control Systems Letters submission (PaperPlaza)
1. Before submitting, open the live L-CSS author page and re-check: 6-page limit including references, abstract of 200 words or
   fewer, template, preprint policy, AI-disclosure wording. Tell the Director if anything differs from `.lab/gates/venue.md`.
2. Create or log in to your PaperPlaza account; make sure your ORCID (0009-0005-6893-2677) is linked in your profile (required for
   every author).
3. Choose "IEEE Control Systems Letters", "Submit a contribution". Upload `paper/main.pdf` only (PDF only, no source files). Paste
   the title and abstract from the PDF.
4. Cover message (optional box), suggested text: "This letter is submitted to L-CSS only. An extended version with complete
   proofs, the full pre-registered protocol and all results is posted as a preprint at <arXiv id or TechRxiv DOI>; it is referenced
   as permitted for extended material. Code and data: https://github.com/CAN-Aidoo/minigrid-shield. AI-assistance is disclosed in
   the Acknowledgment."
5. Do not select the joint CDC/ACC option (it requires presenting at the conference).
6. Submit and save the confirmation e-mail and submission number.

## (f) After publishing
Send the Director: the Zenodo version DOI and concept DOI, the arXiv identifier or TechRxiv DOI, and the L-CSS submission number.
The Director then runs `/lab-release finalise <paper-doi> <code-doi>` to insert the identifiers into the README, `CITATION.cff`, the
papers and the CV/portfolio entries. Finally, in Zenodo add the related identifier "Is supplement to <preprint DOI>", and in the
preprint record add the Zenodo DOI.
