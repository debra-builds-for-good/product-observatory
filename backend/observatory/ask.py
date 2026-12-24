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


TOOL_FUNCS: dict[str, Callable[..., Any]] = {
    "list_products": list_products, "get_product_report": get_product_report,
    "get_weekly_series": get_weekly_series, "compare_products": compare_products,
    "get_anomalies": get_anomalies, "get_customer_segments": get_customer_segments,
}

_PID = {"type": "string", "description": "Product id from list_products, e.g. 'oat'"}
TOOLS = [
    {"name": "list_products", "description": "All products with id, category, status and 13-week sales change.",
     "input_schema": {"type": "object", "properties": {}}},
    {"name": "get_product_report", "description": "Full statistics for one product: units, trend, penetration, "
     "repeat rate, every promotion with its uplift and 95% interval, anomalies and the ranked insights.",
     "input_schema": {"type": "object", "properties": {"product_id": _PID}, "required": ["product_id"]}},
    {"name": "get_weekly_series", "description": "Week-by-week units, revenue, expected range and flags for one product.",
     "input_schema": {"type": "object", "properties": {"product_id": _PID, "weeks": {"type": "integer", "minimum": 1,
                      "maximum": 26}}, "required": ["product_id"]}},
    {"name": "compare_products", "description": "Rank all products by one metric.",
     "input_schema": {"type": "object", "properties": {"metric": {"type": "string", "enum": list(METRICS)}},
                      "required": ["metric"]}},
    {"name": "get_anomalies", "description": "Every week flagged as unusual, across all products.",
     "input_schema": {"type": "object", "properties": {}}},
    {"name": "get_customer_segments", "description": "Customer segments from hierarchical clustering, with sizes and profiles.",
     "input_schema": {"type": "object", "properties": {}}},
]


def run_tool(name: str, args: dict) -> Any:
    fn = TOOL_FUNCS.get(name)
    if fn is None:
        return {"error": f"Unknown tool {name}"}
    try:
        return fn(**args)
    except KeyError as e:
        return {"error": f"Unknown product {e}. Call list_products for valid ids."}
    except TypeError as e:
        return {"error": f"Bad arguments: {e}"}


SYSTEM_PROMPT = """You answer questions from a category manager about weekly product sales and loyalty-card customers.
The data is synthetic: 12 grocery products, 26 weeks, about 5,000 customers.

Rules:
- Use the tools for every figure. Never estimate or invent a number; if the tools can't answer, say so.
- Quote numbers as the tools give them, with units (units sold, %, points, £) and the week where relevant.
- A promotion "worked" only if its 95% interval is entirely above zero; if it spans zero, call it inconclusive.
- Anomalies are weeks far outside the expected range; say whether they were drops or spikes.
- Keep answers short: 2-5 sentences, or a short list when comparing products. No preamble.
"""


# ---------------------------------------------------------------- grounding check
_NUM = re.compile(r"(?<![\w.])[-+]?\d[\d,]*(?:\.\d+)?")


def _numbers_in(obj: Any) -> list[float]:
    if isinstance(obj, bool) or obj is None:
        return []
    if isinstance(obj, (int, float)):
        return [float(obj)]
    if isinstance(obj, str):
        return [float(m.replace(",", "")) for m in _NUM.findall(obj)]
    if isinstance(obj, dict):
        return [n for v in obj.values() for n in _numbers_in(v)]
    if isinstance(obj, (list, tuple)):
        return [n for v in obj for n in _numbers_in(v)]
    return []


def ungrounded_numbers(answer: str, trace: list[dict]) -> list[str]:
    """Numbers in the answer that no tool result supports (allowing for rounding and sign)."""
    known = set()
    for t in trace:
        for n in _numbers_in(t.get("result")):
            known.add(abs(n))
    out = []
    for m in _NUM.findall(answer):
        v = abs(float(m.replace(",", "")))
        if v <= 26 and float(v).is_integer():        # small whole numbers: weeks, counts, list positions
            continue
        if not any(abs(v - k) <= max(0.51, 0.005 * k) for k in known):
            out.append(m)
    return out


# ---------------------------------------------------------------- Claude
class AskAgent:
    def __init__(self, client: Any | None = None, model: str = DEFAULT_MODEL, max_steps: int = MAX_STEPS):
        if client is None:
            import anthropic
            client = anthropic.Anthropic()
        self.client, self.model, self.max_steps = client, model, max_steps

    def answer(self, question: str) -> tuple[str, list[dict]]:
        trace: list[dict] = []
        messages: list[dict] = [{"role": "user", "content": question}]
        for step in range(self.max_steps):
            resp = self.client.messages.create(model=self.model, max_tokens=1024, system=SYSTEM_PROMPT,
                                               tools=TOOLS, messages=messages)
            messages.append({"role": "assistant", "content": resp.content})
            uses = [b for b in resp.content if getattr(b, "type", None) == "tool_use"]
            if not uses:
                text = "".join(getattr(b, "text", "") for b in resp.content if getattr(b, "type", None) == "text").strip()
                return text or "I couldn't find an answer in the data.", trace
            results = []
            for tu in uses:
                out = run_tool(tu.name, dict(tu.input))
                trace.append({"step": step, "tool": tu.name, "input": dict(tu.input), "result": out})
                results.append({"type": "tool_result", "tool_use_id": tu.id, "content": json.dumps(out, default=str)})
            messages.append({"role": "user", "content": results})
        return "I ran out of steps before finishing. Try a narrower question.", trace


