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


