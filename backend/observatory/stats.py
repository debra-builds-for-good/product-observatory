"""Weekly series statistics: baseline, expected range, anomalies, promotion uplift, trend.

A faithful Python port of the portfolio prototype's analyse() function, so the
app and the prototype agree to the decimal (tests/test_stats.py checks this
against the prototype's own output).

    Baseline   straight-line fit to the previous K=8 normal weeks (no promotion,
               not already flagged), projected to this week. Needs 5+ such weeks.
    Spread     robust: 1.4826 x median absolute residual, floored at 4% of the mean,
               so one past outlier can't widen today's range.
    Anomaly    a non-promotion week more than Z=3.5 spreads from its baseline.
    Uplift     mean of (promo week / baseline - 1); 95% interval from the spread of
               normal weeks' ratios to their baselines.
    Trend      mean of the last 13 weeks against the 13 before.

Three deliberate changes from the prototype, all on by default and each chosen
by evaluating against planted events over 20 synthetic datasets (see
evaluation.py). Together they cut false alarms from 9.3 to 1.6 per 100 normal
weeks, with recall moving from 95% to 94%:

    Level shift  Flagged weeks are left out of later baselines, so a change that
                 lasts (a seasonal upswing, a permanent price change) would keep
                 being flagged week after week. When a run of flagged weeks
                 reaches LEVEL_SHIFT_AFTER (3), those weeks are reclassified as a
                 level shift: they stop being anomalies and go back into the
                 baseline, which then follows the new level. Short events
                 (a 1-2 week stock-out or viral spike) stay anomalies.
    Spread from 13 weeks
                 The baseline is still fitted to the last 8 normal weeks, but the
                 noise spread is measured over the last 13: a median of 8
                 residuals is too unsteady and often too small.
    Small-sample correction
                 Residuals from a 2-parameter line fitted to n points run small,
                 so the spread is scaled by sqrt(n / (n - 2)).

analyse(units, promo, **PROTOTYPE) reproduces the prototype exactly.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from statistics import median
from typing import Sequence

K = 8
Z = 3.5
MIN_HISTORY = 5
SPREAD_FLOOR = 0.04
TREND_WINDOW = 13
LEVEL_SHIFT_AFTER = 3
SPREAD_WEEKS = 13

# The portfolio prototype's original method, kept for comparison and for the parity test.
PROTOTYPE = {"level_shift_after": None, "spread_weeks": K, "dof_correction": False}


def _mean(a: Sequence[float]) -> float:
    return sum(a) / len(a)


def _sd(a: Sequence[float]) -> float:
    if not a:
        return float("nan")
    m = _mean(a)
    return math.sqrt(sum((x - m) ** 2 for x in a) / max(1, len(a) - 1))


@dataclass
class SeriesStats:
    base: list[float | None] = field(default_factory=list)
    lo: list[float | None] = field(default_factory=list)
    hi: list[float | None] = field(default_factory=list)
    z: list[float | None] = field(default_factory=list)
    anomalies: list[int] = field(default_factory=list)
    shifts: list[list[int]] = field(default_factory=list)      # runs reclassified as level shifts
    lift: float | None = None
    lift_lo: float | None = None
    lift_hi: float | None = None
    trend13: float | None = None


def analyse(units: Sequence[float], promo: set[int],
            level_shift_after: int | None = LEVEL_SHIFT_AFTER,
            spread_weeks: int = SPREAD_WEEKS, dof_correction: bool = True) -> SeriesStats:
    s = SeriesStats()
    for i in range(len(units)):
        hist: list[tuple[int, float]] = []
        j = i - 1
        while j >= 0 and len(hist) < max(K, spread_weeks):
            if j not in promo and j not in s.anomalies:
                hist.append((j, units[j]))
            j -= 1
        fit_hist, hist = hist[:K], hist
        if len(fit_hist) < MIN_HISTORY:
            s.base.append(None); s.lo.append(None); s.hi.append(None); s.z.append(None)
            continue
        mx = _mean([h[0] for h in fit_hist])
        my = _mean([h[1] for h in fit_hist])
        slope = sum((x - mx) * (y - my) for x, y in fit_hist) / sum((x - mx) ** 2 for x, _ in fit_hist)
        res = [y - (my + slope * (x - mx)) for x, y in hist[:spread_weeks]]
        spread = 1.4826 * median([abs(r) for r in res])
        if dof_correction:
            spread *= math.sqrt(len(res) / max(1, len(res) - 2))     # residuals of a 2-parameter fit run small
        spread = max(spread, my * SPREAD_FLOOR)
        m = my + slope * (i - mx)
        zz = (units[i] - m) / spread
        s.base.append(m); s.lo.append(m - Z * spread); s.hi.append(m + Z * spread); s.z.append(zz)
        if i not in promo and abs(zz) > Z:
            s.anomalies.append(i)
            if level_shift_after:
                above = [b is not None and u > b for u, b in zip(units, s.base)]
                run = anomaly_runs(s.anomalies, above)[-1]
                if len(run) >= level_shift_after:
                    s.anomalies = s.anomalies[:-len(run)]
                    if s.shifts and s.shifts[-1][-1] == run[0] - 1:
                        s.shifts[-1].extend(run)
                    else:
                        s.shifts.append(run)
        elif s.shifts and s.shifts[-1][-1] == i - 1 and i not in promo and abs(zz) > 2:
            s.shifts[-1].append(i)          # still settling at the new level

    promo_weeks = [i for i in sorted(promo) if i < len(units) and s.base[i] is not None]
    lifts = [units[i] / s.base[i] - 1 for i in promo_weeks]
    resid = [v / s.base[i] - 1 for i, v in enumerate(units)
             if s.base[i] is not None and i not in promo and i not in s.anomalies]
    if lifts and len(resid) >= 2:
        sd = _sd(resid)
        se = math.sqrt(sd ** 2 / max(1, len(promo_weeks)) + sd ** 2 / len(resid))
        s.lift = _mean(lifts)
        s.lift_lo, s.lift_hi = s.lift - 1.96 * se, s.lift + 1.96 * se
    if len(units) >= 2 * TREND_WINDOW:
        recent = _mean(units[-TREND_WINDOW:])
        prior = _mean(units[-2 * TREND_WINDOW:-TREND_WINDOW])
        s.trend13 = recent / prior - 1 if prior else None
    return s


def anomaly_runs(anomalies: list[int], above: Sequence[bool] | None = None) -> list[list[int]]:
    """Group consecutive anomalous weeks: [17, 21, 22] -> [[17], [21, 22]].
    With `above` (week i is above its baseline), a dip next to a spike starts a new run."""
    runs: list[list[int]] = []
    for i in anomalies:
        if runs and runs[-1][-1] == i - 1 and (above is None or above[i] == above[i - 1]):
            runs[-1].append(i)
        else:
            runs.append([i])
    return runs
