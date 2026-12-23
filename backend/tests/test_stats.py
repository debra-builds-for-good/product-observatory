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


def test_flat_series_has_no_anomalies_and_needs_history():
    s = analyse([100.0] * 12, set())
    assert s.anomalies == [] and s.base[:5] == [None] * 5 and s.base[5] == pytest.approx(100)


def test_spike_is_flagged_and_excluded_from_later_baselines():
    units = [100, 102, 98, 101, 99, 100, 103, 97, 300, 100, 101]
    s = analyse(units, set())
    assert s.anomalies == [8]
    assert s.base[9] == pytest.approx(s.base[10], rel=0.05)     # the spike didn't drag the baseline up


def test_promotion_week_is_never_an_anomaly_and_lift_is_measured():
    units = [100, 101, 99, 100, 102, 98, 100, 101, 150, 100]
    s = analyse(units, {8})
    assert 8 not in s.anomalies
    assert s.lift == pytest.approx(0.5, abs=0.03) and s.lift_lo > 0


def test_no_promotions_means_no_lift():
    assert analyse([100.0] * 26, set()).lift is None


def test_anomaly_runs():
    assert anomaly_runs([17, 21, 22, 25]) == [[17], [21, 22], [25]]
    above = [False] * 30
    above[21] = True
    assert anomaly_runs([20, 21], above) == [[20], [21]]       # a dip next to a spike is two events


def test_lasting_change_becomes_a_level_shift_not_an_endless_anomaly():
    units = [100, 101, 99, 100, 102, 98, 100, 101, 99, 100] + [140, 141, 139, 142, 140, 138, 141, 140]
    proto = analyse(units, set(), **PROTOTYPE)
    assert proto.anomalies == list(range(10, 18))                 # prototype: flagged forever
    s = analyse(units, set())
    assert s.anomalies == [] and s.shifts and s.shifts[0][0] == 10
    assert s.base[17] == pytest.approx(140, rel=0.10)             # baseline has caught up with the new level


def test_short_stock_out_stays_an_anomaly():
    units = [100, 101, 99, 100, 102, 98, 100, 101, 40, 45, 100, 99]
    s = analyse(units, set())
    assert s.anomalies == [8, 9] and s.shifts == []
