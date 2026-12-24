"""Product reports from the transaction tables.

Weekly units and revenue are summed from basket_items; penetration and repeat
rate are measured from which customers bought in which weeks. The statistics
themselves live in stats.py.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from functools import lru_cache

import pandas as pd
from sqlalchemy import func, select

from .db import get_engine, session_scope
from .models import Insight, Overview, PeriodPair, ProductReport, ProductSummary, Status, WeekPoint
from .orm import Basket, BasketItem, Category, Product, Promotion, Week
from .stats import TREND_WINDOW, Z, SeriesStats, analyse, anomaly_runs


def label(d: date) -> str:
    return f"{d.day} {d.strftime('%b')}"


def pct(x: float, digits: int = 1) -> str:
    return f"{'+' if x > 0 else ''}{x * 100:.{digits}f}%"


def fmt(n: float) -> str:
    return f"{round(n):,}"


# ---------------------------------------------------------------- data access
def data_version() -> tuple:
    """Changes whenever the generated data changes, so cached reports are rebuilt."""
    with session_scope() as s:
        return (s.scalar(select(func.count(BasketItem.id))), s.scalar(select(func.max(BasketItem.id))),
                s.scalar(select(func.count(Promotion.id))))


@dataclass
class Frame:
    weeks: list[date]
    products: pd.DataFrame        # id, sku, name, category, price
    weekly: pd.DataFrame          # product_id x week_index -> units, revenue
    purchases: pd.DataFrame       # distinct (product_id, customer_id, week_index)
    visits: pd.DataFrame          # distinct (customer_id, week_index)
    promos: pd.DataFrame          # product_id, week_index, discount_pct


@lru_cache(maxsize=2)
def _load(version: tuple) -> Frame:
    eng = get_engine()
    with eng.connect() as c:
        weeks = [r[0] for r in c.execute(select(Week.week_start).order_by(Week.week_index))]
        products = pd.read_sql(select(Product.id, Product.sku, Product.name, Category.name.label("category"),
                                      Product.base_price.label("price")).join(Category).order_by(Category.id, Product.id), c)
        lines = pd.read_sql(select(BasketItem.product_id, Basket.customer_id, Week.week_index, BasketItem.quantity,
                                   BasketItem.unit_price).join(Basket, BasketItem.basket_id == Basket.id)
                            .join(Week, Basket.week_start == Week.week_start), c)
        visits = pd.read_sql(select(Basket.customer_id, Week.week_index).join(Week, Basket.week_start == Week.week_start)
                             .distinct(), c)
        promos = pd.read_sql(select(Promotion.product_id, Week.week_index, Promotion.discount_pct)
                             .join(Week, Promotion.week_start == Week.week_start), c)
    products["price"] = products["price"].astype(float)
    lines["revenue"] = lines["quantity"] * lines["unit_price"].astype(float)
    idx = pd.MultiIndex.from_product([products["id"], range(len(weeks))], names=["product_id", "week_index"])
    weekly = (lines.groupby(["product_id", "week_index"])[["quantity", "revenue"]].sum()
              .reindex(idx, fill_value=0).rename(columns={"quantity": "units"}))
    purchases = lines[["product_id", "customer_id", "week_index"]].drop_duplicates()
    return Frame(weeks, products, weekly, purchases, visits, promos)


def frame() -> Frame:
    return _load(data_version())


# ---------------------------------------------------------------- customer measures
def _periods(n: int) -> tuple[range, range]:
    return range(n - TREND_WINDOW, n), range(n - 2 * TREND_WINDOW, n - TREND_WINDOW)


def _penetration_and_repeat(f: Frame, product_id: str) -> tuple[PeriodPair, PeriodPair]:
    out = []
    bought = f.purchases[f.purchases["product_id"] == product_id]
    for period in _periods(len(f.weeks)):
        active = f.visits[f.visits["week_index"].isin(period)]["customer_id"].nunique()
        b = bought[bought["week_index"].isin(period)]
        weeks_per_buyer = b.groupby("customer_id")["week_index"].nunique()
        pen = 100 * len(weeks_per_buyer) / active if active else 0.0
        rep = 100 * (weeks_per_buyer >= 2).mean() if len(weeks_per_buyer) else 0.0
        out.append((pen, rep))
    (pen_r, rep_r), (pen_p, rep_p) = out
    return PeriodPair(recent=round(pen_r, 2), prior=round(pen_p, 2)), PeriodPair(recent=round(rep_r, 2), prior=round(rep_p, 2))


# ---------------------------------------------------------------- insights (ported from the prototype)
def _insights(pid: str, name: str, weeks: list[date], units: list[int], s: SeriesStats,
              pen: PeriodPair, rep: PeriodPair) -> list[Insight]:
    out: list[Insight] = []
    n = len(units)
    above = [b is not None and u > b for u, b in zip(units, s.base)]
    for run in anomaly_runs(s.anomalies, above):
        i, last = run[0], run[-1]
        drop = units[i] < s.base[i]
        after = last + 1
        back = after < n and s.z[after] is not None and abs(s.z[after]) < Z
        peak = min(run, key=lambda k: units[k]) if drop else max(run, key=lambda k: units[k])
        head = (f"w/c {label(weeks[i])} to {label(weeks[last])}: {len(run)} unusual weeks in a row, "
                f"{'falling to' if drop else 'peaking at'} {fmt(units[peak])} units") if len(run) > 1 else \
               f"w/c {label(weeks[i])}: {fmt(units[i])} units"
        why = ("A drop this sharp outside a promotion usually means a supply problem; check availability "
               "and stock-outs for that week.") if drop else \
              "An unplanned spike like this often follows external demand, such as social media or weather."
        if after >= n:
            tail = " This is the latest week, so check it now."
        elif after in s.anomalies:
            tail = " The following week was unusual in the other direction, so look at the two together."
        else:
            tail = (" Sales returned to the normal range afterwards." if back else
                    " Sales have not yet returned to the normal range.")
        k = i if len(run) == 1 else peak
        out.append(Insight(product_id=pid, product_name=name, priority=3, kind="anomaly", tone="critical",
                           text=f"{head}, {pct(units[k] / s.base[k] - 1, 0)} vs a baseline of {fmt(s.base[k])} "
                                f"(z = {s.z[k]:.1f}). {why}{tail}", weight=max(abs(s.z[k]) for k in run)))
    if s.lift is not None:
        if s.lift_lo > 0:
            strength = ("The effect is clearly larger than normal week-to-week noise." if s.lift_lo > 0.05 else
                        "The interval only just clears zero, so treat it as a weak signal and test again before relying on it.")
            out.append(Insight(product_id=pid, product_name=name, priority=2, kind="promotion", tone="good",
                               text=f"Promotions lifted sales by {pct(s.lift, 0)} on average (95% CI {pct(s.lift_lo, 0)} "
                                    f"to {pct(s.lift_hi, 0)}). {strength}", weight=s.lift))
        elif s.lift_hi < 0:
            out.append(Insight(product_id=pid, product_name=name, priority=2, kind="promotion", tone="warning",
                               text=f"Promotion weeks sold {pct(s.lift, 0)} against their baseline (95% CI {pct(s.lift_lo, 0)} "
                                    f"to {pct(s.lift_hi, 0)}), so the whole interval is below zero. The promotion is "
                                    f"associated with lower sales; check pricing, display and stock in those weeks.",
                               weight=abs(s.lift)))
        else:
            out.append(Insight(product_id=pid, product_name=name, priority=2, kind="promotion", tone="neutral",
                               text=f"Promotion uplift of {pct(s.lift, 0)} is inconclusive: the 95% interval "
                                    f"({pct(s.lift_lo, 0)} to {pct(s.lift_hi, 0)}) includes zero. On this evidence the "
                                    f"discount gave margin away without a measurable lift.", weight=abs(s.lift)))
    pd_, rd = pen.recent - pen.prior, rep.recent - rep.prior
    pts = lambda v: f"{abs(v):.1f} pts"  # noqa: E731
    t = s.trend13 or 0.0
    if abs(t) > 0.04:
        if t > 0:
            why = (f"Penetration is up {pts(pd_)}, so the product is reaching new customers." if pd_ > 0.3 else
                   f"Penetration fell {pts(pd_)}, so growth is coming from existing customers buying more." if pd_ < -0.3 else
                   "Penetration is flat, so growth is coming from existing customers buying more often.")
        else:
            why = (f"Penetration fell {pts(pd_)} and repeat rate fell {pts(rd)}: fewer customers are buying, and fewer "
                   "come back. That points to retention, not just reach." if pd_ < -0.3 and rd < -1.0 else
                   f"Penetration fell {pts(pd_)} while repeat rate held at {rep.recent:.0f}%: fewer customers are buying, "
                   "but those who do keep coming back. That points to reach, not retention." if pd_ < -0.3 else
                   f"Penetration rose {pts(pd_)}, so more customers are trying it but buying less each time." if pd_ > 0.3 else
                   "Penetration is flat, so existing customers are buying less often.")
        out.append(Insight(product_id=pid, product_name=name, priority=1, kind="trend",
                           tone="good" if t > 0 else "warning",
                           text=f"Sales are {'up' if t > 0 else 'down'} {abs(t) * 100:.1f}% on the previous 13 weeks. {why}",
                           weight=abs(t)))
    else:
        follow = ("The underlying trend is steady, so the flagged week is the only thing to follow up."
                  if s.anomalies else "Nothing here needs action.")
        out.append(Insight(product_id=pid, product_name=name, priority=1, kind="stable", tone="neutral",
                           text=f"Sales are stable ({pct(t)} vs the previous 13 weeks) and penetration moved "
                                f"{'+' if pd_ >= 0 else ''}{pd_:.1f} pts. {follow}", weight=0.0))
    return sorted(out, key=lambda x: (-x.priority, -x.weight))


# ---------------------------------------------------------------- reports
def _status(s: SeriesStats) -> Status | None:
    if s.anomalies:
        return Status(kind="anomaly", label="Anomaly")
    if s.lift is not None and s.lift_lo > 0:
        return Status(kind="promo_works", label="Promo works")
    if s.lift is not None and s.lift_hi < 0:
        return Status(kind="promo_negative", label="Promo backfired")
    if s.lift is not None:
        return Status(kind="promo_inconclusive", label="Promo inconclusive")
    return None


@lru_cache(maxsize=64)
def _report(version: tuple, product_id: str) -> ProductReport:
    f = _load(version)
    row = f.products[f.products["id"] == product_id]
    if row.empty:
        raise KeyError(product_id)
    p = row.iloc[0]
    w = f.weekly.loc[product_id]
    units = [int(u) for u in w["units"]]
    revenue = [round(float(r), 2) for r in w["revenue"]]
    pr = f.promos[f.promos["product_id"] == product_id]
    discount = dict(zip(pr["week_index"], pr["discount_pct"]))
    s = analyse(units, set(discount))
    pen, rep = _penetration_and_repeat(f, product_id)
    series = [WeekPoint(week_start=d.isoformat(), label=label(d), units=units[i], revenue=revenue[i],
                        baseline=_r(s.base[i]), lo=_r(s.lo[i]), hi=_r(s.hi[i]), z=_r(s.z[i], 3),
                        promotion_discount_pct=int(discount[i]) if i in discount else None,
                        anomaly=i in s.anomalies) for i, d in enumerate(f.weeks)]
    return ProductReport(
        id=p["id"], sku=p["sku"], name=p["name"], category=p["category"], price=float(p["price"]),
        status=_status(s), trend13=_r(s.trend13, 4), units_last13=sum(units[-TREND_WINDOW:]), sparkline=units,
        anomaly_count=len(s.anomalies), lift=_r(s.lift, 4), lift_lo=_r(s.lift_lo, 4), lift_hi=_r(s.lift_hi, 4),
        promotion_count=len(discount), series=series, penetration=pen, repeat_rate=rep,
        insights=_insights(p["id"], p["name"], f.weeks, units, s, pen, rep))


def _r(x: float | None, digits: int = 1) -> float | None:
    return None if x is None else round(x, digits)


def product_ids() -> list[str]:
    return list(frame().products["id"])


def product_report(product_id: str) -> ProductReport:
    return _report(data_version(), product_id)


def overview() -> Overview:
    version = data_version()
    f = _load(version)
    reports = [_report(version, pid) for pid in f.products["id"]]
    recent, _ = _periods(len(f.weeks))
    v = f.visits[f.visits["week_index"].isin(recent)]
    with session_scope() as s:
        baskets = s.scalar(select(func.count(Basket.id)).where(Basket.week_start >= f.weeks[recent.start]))
    insights = sorted((i for r in reports for i in r.insights), key=lambda x: (-x.priority, -x.weight))
    return Overview(weeks=[label(d) for d in f.weeks], first_week=f.weeks[0].isoformat(), last_week=f.weeks[-1].isoformat(),
                    customers_active_last13=int(v["customer_id"].nunique()), baskets_last13=int(baskets),
                    products=[ProductSummary(**r.model_dump(include=set(ProductSummary.model_fields))) for r in reports],
                    insights=insights)
