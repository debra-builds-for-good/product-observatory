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


# ---------------------------------------------------------------- offline router
def _find_product(q: str) -> str | None:
    ql = q.lower()
    products = list_products()
    for p in products:                                  # full name or id
        if p["name"].lower() in ql or re.search(rf"\b{re.escape(p['product_id'])}\b", ql):
            return p["product_id"]
    words = re.findall(r"[a-z]+", ql)
    vocab = {}
    for p in products:
        for w in re.findall(r"[a-z]+", p["name"].lower()):
            if len(w) > 3 and w not in {"drink", "loaf", "pack", "based"}:
                vocab.setdefault(w, p["product_id"])
    for w in words:
        hit = get_close_matches(w, vocab, n=1, cutoff=0.85)
        if hit:
            return vocab[hit[0]]
    return None


def _has(q: str, *words: str) -> bool:
    return any(re.search(rf"\b{w}", q) for w in words)


def answer_offline(question: str) -> tuple[str, list[dict]]:
    q = question.lower()
    trace: list[dict] = []

    def call(name: str, **args):
        out = run_tool(name, args)
        trace.append({"step": len(trace), "tool": name, "input": args, "result": out})
        return out

    pid = _find_product(q)
    if _has(q, "segment", "cluster", "type of customer", "kinds of customer", "who shops", "who buys"):
        s = call("get_customer_segments")
        parts = [f"{g['name']} ({g['customers']:,} customers, {g['share_pct']}%)" for g in s["segments"]]
        return (f"Clustering {s['customers_clustered']:,} customers found {len(parts)} segments: "
                + "; ".join(parts) + ". Open the Customers view for each segment's profile."), trace
    if _has(q, "anomal", "unusual", "spike", "drop", "stock", "outlier", "weird", "strange"):
        rows = call("get_anomalies")
        if pid:
            name = call("get_product_report", product_id=pid)["name"]
            rows = [r for r in rows if r["product"] == name]
            if not rows:
                return f"No weeks were flagged as unusual for {name}.", trace
        if not rows:
            return "No weeks were flagged as unusual.", trace
        lines = [f"{r['product']}, w/c {r['week']}: {r['units']:,} units against an expected {round(r['expected_units']):,} "
                 f"({r['direction']}, z = {r['z']:.1f})" for r in rows]
        return f"{len(rows)} unusual week{'s' if len(rows) > 1 else ''}: " + "; ".join(lines) + ".", trace
    if _has(q, "promo", "discount", "offer", "deal", "uplift"):
        if pid:
            r = call("get_product_report", product_id=pid)
            if r["average_promotion_uplift_pct"] is None:
                return f"{r['name']} had no promotions in these 26 weeks.", trace
            lo, hi = r["uplift_95ci_pct"]
            verdict = ("it worked" if lo > 0 else "it backfired" if hi < 0 else "the result is inconclusive")
            return (f"{r['name']} ran {len(r['promotions'])} promotion week{'s' if len(r['promotions']) > 1 else ''} "
                    f"({', '.join('w/c ' + p['week'] for p in r['promotions'])}). Average uplift was "
                    f"{r['average_promotion_uplift_pct']:+.1f}% with a 95% interval of {lo:+.1f}% to {hi:+.1f}%, so {verdict}."), trace
        c = call("compare_products", metric="promotion_uplift")["ranking"]
        best, worst = c[0], c[-1]
        return (f"Highest average promotion uplift: {best['name']} ({best['value']:+.1f}%). Lowest: {worst['name']} "
                f"({worst['value']:+.1f}%). Ask about a product by name for its 95% interval and verdict."), trace
    if _has(q, "penetration", "reach", "how many customers", "share of customers"):
        if pid:
            r = call("get_product_report", product_id=pid)
            p = r["penetration_pct"]
            return (f"{p['last_13_weeks']:.1f}% of active customers bought {r['name']} in the last 13 weeks, "
                    f"against {p['previous_13_weeks']:.1f}% in the 13 weeks before."), trace
        c = call("compare_products", metric="penetration_change")["ranking"]
        return (f"Biggest gain in penetration: {c[0]['name']} ({c[0]['value']:+.1f} points). "
                f"Biggest fall: {c[-1]['name']} ({c[-1]['value']:+.1f} points)."), trace
    if _has(q, "repeat", "loyal", "retention", "come back", "return"):
        if pid:
            r = call("get_product_report", product_id=pid)
            p = r["repeat_rate_pct"]
            return (f"{p['last_13_weeks']:.1f}% of {r['name']} buyers bought it in two or more different weeks in the last "
                    f"13 weeks, against {p['previous_13_weeks']:.1f}% before."), trace
        c = call("compare_products", metric="repeat_rate")["ranking"]
        return (f"Highest repeat rate: {c[0]['name']} ({c[0]['value']:.1f}%). Lowest: {c[-1]['name']} "
                f"({c[-1]['value']:.1f}%)."), trace
    if not pid and _has(q, "grow", "best", "worst", "declin", "fall", "trend", "up", "down", "fastest", "biggest", "top"):
        c = call("compare_products", metric="sales_change_13wk")["ranking"]
        up = [f"{r['name']} ({r['value']:+.1f}%)" for r in c[:3]]
        down = [f"{r['name']} ({r['value']:+.1f}%)" for r in c[-3:][::-1]]
        return f"Fastest growing over the last 13 weeks: {', '.join(up)}. Fastest declining: {', '.join(down)}.", trace
    if pid:
        r = call("get_product_report", product_id=pid)
        return (f"{r['name']}: {r['units_last_13_weeks']:,} units in the last 13 weeks ({r['sales_change_13wk_pct']:+.1f}% on "
                f"the 13 before). " + " ".join(r["insights"][:2])), trace
    o = call("list_products")
    flagged = [p["name"] for p in o if p["status"] == "Anomaly"]
    return ("I can answer questions about promotions, unusual weeks, trends, penetration, repeat rate and customer "
            f"segments for the {len(o)} products. Products with unusual weeks right now: "
            f"{', '.join(flagged) or 'none'}. Try: \"Did the Oat Drink promotion work?\""), trace


# ---------------------------------------------------------------- entry point
def ask(question: str, offline: bool = False, agent: AskAgent | None = None) -> AskResponse:
    use_llm = (agent is not None or llm_available()) and not offline
    if use_llm:
        agent = agent or AskAgent()
        answer, trace = agent.answer(question)
        mode, model = "claude", agent.model
    else:
        answer, trace = answer_offline(question)
        mode, model = "offline", None
    with session_scope() as s:
        row = Question(question=question.strip(), mode=mode, model=model, answer=answer)
        row.tool_calls = [QuestionToolCall(step=n, tool=t["tool"], input=t["input"],
                                           result=json.loads(json.dumps(t["result"], default=str))) for n, t in enumerate(trace)]
        s.add(row)
        s.flush()
        return _response(row)


def _response(row: Question) -> AskResponse:
    trace = [{"step": t.step, "tool": t.tool, "input": t.input, "result": t.result} for t in row.tool_calls]
    asked = row.asked_at
    return AskResponse(id=row.id, question=row.question, answer=row.answer, mode=row.mode, model=row.model,
                       asked_at=asked.isoformat(timespec="seconds").replace("+00:00", "Z") if asked.tzinfo else asked.isoformat(timespec="seconds") + "Z",
                       trace=trace, ungrounded_numbers=ungrounded_numbers(row.answer, trace))


def history(limit: int = 20) -> list[AskResponse]:
    from sqlalchemy import select
    from sqlalchemy.orm import selectinload
    with session_scope() as s:
        rows = s.scalars(select(Question).options(selectinload(Question.tool_calls))
                         .order_by(Question.asked_at.desc(), Question.id.desc()).limit(limit)).all()
        return [_response(r) for r in rows]
