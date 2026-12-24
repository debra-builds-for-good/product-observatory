"""How well do the statistics and the clustering recover what was planted?

The synthetic generator records its ground truth: which product-weeks had a
stock-out or viral spike, how strongly each promotion was set to work, and
which shopper type each customer was generated as. This module scores the
current dataset against it, for both the prototype's original method and the
method the app uses, so the effect of each change is visible.

benchmark.py runs the same scoring over 20 freshly generated datasets.
"""
from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy import select

from . import analytics, segments
from .db import session_scope
from .orm import SyntheticEvent, Week
from .stats import PROTOTYPE, analyse
from .synthetic import PRODUCTS

BENCHMARK_FILE = Path(__file__).parent / "data" / "benchmark.json"
PROMO_WORKS = 0.10        # planted base uplift at or above this should be detected as working
PROMO_NO_EFFECT = 0.05    # at or below this should not be


def promo_truth() -> dict[str, bool]:
    """Product -> should its promotions show a real lift? (as planted in synthetic.py)"""
    out = {}
    for p in PRODUCTS:
        if p.promos:
            planted = max(u for _, u in p.promos.values())
            if planted >= PROMO_WORKS or planted <= PROMO_NO_EFFECT:
                out[p.id] = planted >= PROMO_WORKS
    return out


def score_series(units_by_product: dict[str, list[int]], promos: dict[str, set[int]],
                 planted: set[tuple[str, int]], method: dict) -> dict:
    detected, tested = set(), 0
    verdict_ok = verdict_n = 0
    truth = promo_truth()
    for pid, units in units_by_product.items():
        s = analyse(units, promos.get(pid, set()), **method)
        detected |= {(pid, w) for w in s.anomalies}
        tested += sum(1 for i, b in enumerate(s.base) if b is not None and i not in promos.get(pid, set()))
        if s.lift is not None and pid in truth:
            verdict_ok += truth[pid] == (s.lift_lo > 0)
            verdict_n += 1
    tp = detected & planted
    return {"planted_events": len(planted), "detected": len(tp), "missed": sorted(planted - detected),
            "false_alarms": sorted(detected - planted), "normal_weeks_tested": tested,
            "recall": round(len(tp) / len(planted), 4) if planted else None,
            "false_alarms_per_100_weeks": round(100 * len(detected - planted) / tested, 2) if tested else None,
            "promo_verdicts_correct": verdict_ok, "promo_verdicts_total": verdict_n}


def live() -> dict:
    f = analytics.frame()
    units = {pid: [int(u) for u in f.weekly.loc[pid]["units"]] for pid in f.products["id"]}
    promos = {pid: set(g["week_index"]) for pid, g in f.promos.groupby("product_id")}
    with session_scope() as s:
        planted = {(pid, int(wi)) for pid, wi in s.execute(
            select(SyntheticEvent.product_id, Week.week_index).join(Week, SyntheticEvent.week_start == Week.week_start))}
    names = dict(zip(f.products["id"], f.products["name"]))
    labels = [analytics.label(d) for d in f.weeks]

    def readable(result):
        for key in ("missed", "false_alarms"):
            result[key] = [{"product": names[p], "week": labels[w]} for p, w in result[key]]
        return result

    return {
        "dataset": "current database",
        "anomaly_and_promotion": {
            "prototype": readable(score_series(units, promos, planted, PROTOTYPE)),
            "current": readable(score_series(units, promos, planted, {})),
        },
        "segmentation": segments.archetype_agreement() | {"k": segments.segmentation().k,
                                                          "silhouette": segments.segmentation().silhouette},
        "benchmark": benchmark_results(),
    }


def benchmark_results() -> dict | None:
    return json.loads(BENCHMARK_FILE.read_text()) if BENCHMARK_FILE.exists() else None
