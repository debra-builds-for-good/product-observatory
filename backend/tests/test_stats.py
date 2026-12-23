"""The Python statistics must match the portfolio prototype exactly."""
import json
import math
from pathlib import Path

import pytest

from observatory.stats import PROTOTYPE, analyse, anomaly_runs

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "prototype_analysis.json").read_text())


@pytest.mark.parametrize("p", FIXTURE["products"], ids=lambda p: p["id"])
def test_matches_prototype(p):
    s = analyse(p["units"], set(p["promo"]), **PROTOTYPE)
    assert s.anomalies == p["anom"]
    for ours, theirs in [(s.base, p["base"]), (s.lo, p["lo"]), (s.hi, p["hi"]), (s.z, p["z"])]:
        for a, b in zip(ours, theirs):
            assert (a is None and b is None) or math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)
    for a, b in [(s.lift, p["lift"]), (s.lift_lo, p["liftLo"]), (s.lift_hi, p["liftHi"]), (s.trend13, p["trend13"])]:
        assert math.isclose(a, b, rel_tol=1e-9)


