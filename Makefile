# One command reproduces the paper from results/. Each stage writes only its own outputs.
# Scored results are produced by experiments/scored.py (hourly driver), not by make; `make all` never re-runs experiments.
PY ?= python3
SOURCE_DATE_EPOCH ?= $(shell git log -1 --format=%ct 2>/dev/null)
export SOURCE_DATE_EPOCH
.PHONY: all validate experiments analysis figures numbers test-analysis paper check clean
all: analysis figures paper
validate:    ; $(PY) experiments/validate.py
experiments: ; $(PY) experiments/run.py
analysis:    ; $(PY) -I analysis/analyse.py      # results/scored (+ held-out only after G2) -> analysis/out/*.csv, RESULTS.md, paper/numbers.tex
figures: analysis ; $(PY) -I analysis/figures.py && { for f in figures/scripts/*.py; do [ -e "$$f" ] && $(PY) "$$f"; done; true; }
numbers: analysis figures
test-analysis: ; $(PY) -I -m pytest -q analysis/tests   # synthetic fixtures only
paper:       ; cd paper && latexmk -pdf -interaction=nonstopmode main.tex
check:       ; python3 $${CANLABS_OS:-$$HOME/.claude/plugins/canlabs-research-os}/tools/labcheck.py .
clean:       ; cd paper && latexmk -C
