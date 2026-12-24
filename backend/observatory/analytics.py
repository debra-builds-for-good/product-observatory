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


