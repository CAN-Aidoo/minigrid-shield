"""Pre-registered analysis (PROTOCOL.md section 5). Reads only results/, writes analysis/tables/, analysis/RESULTS.md and
paper/numbers.tex (through labnum). Replace the body; keep the structure."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from labnum import Numbers

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    raw = os.path.join(ROOT, "results", "raw")
    if not os.path.isdir(raw) or not os.listdir(raw):
        print("analyse.py: no scored results yet (results/raw is empty)", file=sys.stderr)
        return 0
    N = Numbers(script=__file__, inputs=["results/raw"])
    # N.add("exampleMacro", value, fmt="{:.2f}", note="what it is")
    N.write()
    return 0


if __name__ == "__main__":
    sys.exit(main())
