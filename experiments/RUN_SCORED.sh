#!/usr/bin/env bash
# One time-boxed session of the scored run, from a fresh clone, in a fresh container. Idempotent: finished jobs (json + matching .done) are skipped,
# unfinished ones are redone, so schedule it repeatedly until the log prints "HELDOUT ALL DONE" (P3 prints "ALL DONE"; the held-out stage, results/scored_heldout/, runs after P3 and the timing benchmark, only while G2 is approved).
#   bash experiments/RUN_SCORED.sh            (from anywhere inside the clone; override the box with WALL=seconds)
# Environment: WALL (default 3000) scored.py time box; GRACE (default 600); VENV (default /tmp/rlvenv); SCORED_DRYRUN=1 for the DEV-day test.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
WALL="${WALL:-3000}"; GRACE="${GRACE:-600}"; VENV="${VENV:-/tmp/rlvenv}"; PY="$VENV/bin/python"
export COMMIT_TRAILER="${COMMIT_TRAILER-}"   # no co-author trailer: commits are the author's own
OUTDIR=results/scored; [ -n "${SCORED_DRYRUN:-}" ] && OUTDIR=results/pilot/scored_dryrun
mkdir -p "$OUTDIR"; LOG="$OUTDIR/driver_$(date -u +%Y%m%dT%H%M%SZ).log"
exec > >(tee -a "$LOG") 2>&1
echo "== RUN_SCORED $(date -u +%FT%TZ) commit $(git rev-parse --short HEAD) wall box ${WALL}s"
git config user.email >/dev/null || { echo "REFUSING: git user.email/user.name not configured in this clone (set them to the committer before scheduling)"; exit 4; }
git config user.name  >/dev/null || { echo "REFUSING: git user.name not configured"; exit 4; }
# 1. environment (skipped when the pinned packages are already importable)
if ! "$PY" -c "import numpy, scipy, pandas, pvlib, torch, stable_baselines3, gymnasium" 2>/dev/null; then
  python3 -m venv "$VENV"; "$VENV/bin/pip" install --quiet --upgrade pip; "$VENV/bin/pip" install --quiet -r experiments/requirements.txt
fi
"$PY" -c "import torch, stable_baselines3 as s; print('torch', torch.__version__, 'sb3', s.__version__)"
# 2. clean tree (code the results depend on must equal HEAD; results/ may differ)
if [ -z "${SCORED_DRYRUN:-}" ] && [ -n "$(git status --porcelain -- experiments analysis PROTOCOL.md heldout)" ]; then echo "REFUSING: code tree not clean"; git status --short -- experiments analysis PROTOCOL.md heldout; exit 2; fi
# 3. quick validation, once per code state (V1-V23, V26; no timing V24/V25)
TREE="$(git rev-parse HEAD:experiments 2>/dev/null || echo none)"; OK="$OUTDIR/validation_quick.ok"
if [ "$(cat "$OK" 2>/dev/null || true)" != "$TREE" ]; then
  "$PY" -I experiments/validate.py --quick --out "$OUTDIR/validation_quick.json" || { echo "VALIDATION FAILED: not starting scored jobs"; exit 3; }
  echo "$TREE" > "$OK"
else echo "validation_quick already passed for this code state"; fi
# 4. scored jobs (time-boxed; commits every 10 jobs, pull --rebase, push; exits 0 at the box)
"$PY" -I experiments/scored.py --confirmed-by-statistician --max-wall-seconds "$WALL" --grace-seconds "$GRACE" --commit-every 10 --push
