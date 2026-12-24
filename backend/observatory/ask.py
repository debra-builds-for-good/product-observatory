"""Ask the data: answer questions about the products and customers.

With ANTHROPIC_API_KEY set, Claude answers using six read-only analytics tools
and must base every figure on what they return. Without a key, a rules-based
router recognises common question types and answers from the same tools.

Either way, every tool call is stored, and a grounding check flags any number
in the answer that doesn't appear in the tool results.
"""
from __future__ import annotations

import json
import os
import re
from difflib import get_close_matches
from typing import Any, Callable

from . import analytics, segments
from .db import session_scope
from .models import AskResponse
from .orm import Question, QuestionToolCall

DEFAULT_MODEL = os.getenv("OBSERVATORY_MODEL", "claude-sonnet-5-5")
MAX_STEPS = int(os.getenv("OBSERVATORY_MAX_STEPS", "8"))


def llm_available() -> bool:
    return bool(os.getenv("ANTHROPIC_API_KEY"))


# ---------------------------------------------------------------- tools (read-only)
def _pct(x):
    return None if x is None else round(100 * x, 1)


def list_products() -> list[dict]:
    return [{"product_id": p.id, "name": p.name, "category": p.category,
             "status": p.status.label if p.status else "Normal",
             "sales_change_13wk_pct": _pct(p.trend13), "units_last_13_weeks": p.units_last13}
            for p in analytics.overview().products]


def get_product_report(product_id: str) -> dict:
    r = analytics.product_report(product_id)
    return {
        "product_id": r.id, "name": r.name, "category": r.category, "price_gbp": r.price,
        "units_last_13_weeks": r.units_last13, "sales_change_13wk_pct": _pct(r.trend13),
        "penetration_pct": {"last_13_weeks": r.penetration.recent, "previous_13_weeks": r.penetration.prior},
        "repeat_rate_pct": {"last_13_weeks": r.repeat_rate.recent, "previous_13_weeks": r.repeat_rate.prior},
        "promotions": [{"week": w.label, "discount_pct": w.promotion_discount_pct, "units": w.units,
                        "expected_units": w.baseline} for w in r.series if w.promotion_discount_pct],
        "average_promotion_uplift_pct": _pct(r.lift),
        "uplift_95ci_pct": None if r.lift is None else [_pct(r.lift_lo), _pct(r.lift_hi)],
        "anomalies": [{"week": w.label, "units": w.units, "expected_units": w.baseline, "z": w.z}
                      for w in r.series if w.anomaly],
        "insights": [i.text for i in r.insights],
    }


def get_weekly_series(product_id: str, weeks: int = 26) -> list[dict]:
    r = analytics.product_report(product_id)
    return [{"week": w.label, "units": w.units, "revenue_gbp": w.revenue, "expected_units": w.baseline,
             "expected_range": None if w.lo is None else [max(0, round(w.lo)), round(w.hi)],
             "promotion": w.promotion_discount_pct is not None, "anomaly": w.anomaly}
            for w in r.series[-max(1, min(26, int(weeks))):]]


METRICS = {
    "sales_change_13wk": ("13-week sales change, %", lambda r: _pct(r.trend13)),
    "promotion_uplift": ("average promotion uplift, %", lambda r: _pct(r.lift)),
    "penetration": ("penetration, last 13 weeks, %", lambda r: r.penetration.recent),
    "penetration_change": ("penetration change, points", lambda r: round(r.penetration.recent - r.penetration.prior, 1)),
    "repeat_rate": ("repeat rate, last 13 weeks, %", lambda r: r.repeat_rate.recent),
    "units_last_13_weeks": ("units, last 13 weeks", lambda r: r.units_last13),
}


def compare_products(metric: str) -> dict:
    if metric not in METRICS:
        return {"error": f"Unknown metric. Use one of: {', '.join(METRICS)}"}
    label_, fn = METRICS[metric]
    rows = [(r.name, fn(r)) for r in (analytics.product_report(p) for p in analytics.product_ids())]
    rows = sorted([x for x in rows if x[1] is not None], key=lambda x: x[1], reverse=True)
    return {"metric": label_, "ranking": [{"name": n, "value": v} for n, v in rows]}


def get_anomalies() -> list[dict]:
    out = []
    for pid in analytics.product_ids():
        r = analytics.product_report(pid)
        out += [{"product": r.name, "week": w.label, "units": w.units, "expected_units": w.baseline, "z": w.z,
                 "direction": "spike" if w.units > (w.baseline or 0) else "drop"} for w in r.series if w.anomaly]
    return out


def get_customer_segments() -> dict:
    s = segments.segmentation()
    return {"customers_clustered": s.customers, "method": s.method, "segments": [
        {"name": g.name, "customers": g.size, "share_pct": round(100 * g.share, 1), "description": g.description}
        for g in s.segments]}


