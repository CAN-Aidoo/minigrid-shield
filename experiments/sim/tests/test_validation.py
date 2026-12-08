"""pytest wrappers over experiments/validation_checks.py (the single source of the V-checks). Quick subset; the slow checks
(V17, V19d/e, V20, V24) are run by experiments/validate.py and recorded in results/validation.json."""
import pytest
from experiments import validation_checks as V

QUICK = [V.v1, V.v2, V.v3, V.v4, V.v5_v7, V.v8_v10, V.v11, V.v12, V.v13_v14, V.v15, V.v16, V.v18, V.v19a_b_c, V.v21, V.v22, V.v23, V.v26]


@pytest.mark.parametrize("fn", QUICK, ids=lambda f: f.__name__)
def test_v_check(fn):
    out = fn(); out = out if isinstance(out, list) else [out]
    bad = [(r["id"], r["measured"]) for r in out if r["status"] != "PASS"]
    assert not bad, bad
