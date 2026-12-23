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


