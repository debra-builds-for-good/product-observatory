"""Pydantic models: the shapes the API returns and the Ask agent's tools use."""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

Tone = Literal["critical", "good", "warning", "neutral"]


class Status(BaseModel):
    kind: Literal["anomaly", "promo_works", "promo_negative", "promo_inconclusive"]
    label: str


class Insight(BaseModel):
    product_id: str
    product_name: str
    priority: int                     # 3 anomaly, 2 promotion, 1 trend or stable
    kind: Literal["anomaly", "promotion", "trend", "stable"]
    tone: Tone
    text: str
    weight: float = 0.0               # tie-breaker when ranking across products


class WeekPoint(BaseModel):
    week_start: str
    label: str                        # "9 Nov"
    units: int
    revenue: float
    baseline: Optional[float] = None
    lo: Optional[float] = None
    hi: Optional[float] = None
    z: Optional[float] = None
    promotion_discount_pct: Optional[int] = None
    anomaly: bool = False


class PeriodPair(BaseModel):
    recent: float
    prior: float


class ProductSummary(BaseModel):
    id: str
    sku: str
    name: str
    category: str
    price: float
    status: Optional[Status] = None
    trend13: Optional[float] = None
    units_last13: int
    sparkline: list[int]
    anomaly_count: int
    lift: Optional[float] = None
    lift_lo: Optional[float] = None
    lift_hi: Optional[float] = None
    promotion_count: int


class ProductReport(ProductSummary):
    series: list[WeekPoint]
    penetration: PeriodPair           # % of active customers who bought, last 13 weeks vs the 13 before
    repeat_rate: PeriodPair           # % of buyers who bought in 2+ different weeks
    insights: list[Insight]


class Overview(BaseModel):
    weeks: list[str]
    first_week: str
    last_week: str
    customers_active_last13: int
    baskets_last13: int
    products: list[ProductSummary]
    insights: list[Insight]           # all products, most important first


class Segment(BaseModel):
    id: int
    name: str
    description: str
    size: int
    share: float
    profile: dict[str, float]         # feature means for the segment
    lift_vs_all: dict[str, float]     # segment mean / overall mean, per feature


class Segmentation(BaseModel):
    k: int
    customers: int
    method: str
    features: list[str]
    feature_labels: dict[str, str]
    silhouette: float
    silhouette_by_k: dict[int, float]
    segments: list[Segment]
    dendrogram: dict[str, Any]        # icoord, dcoord, leaf sizes for the top of the tree
    cut_height: float


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)


class AskResponse(BaseModel):
    id: int
    question: str
    answer: str
    mode: Literal["claude", "offline"]
    model: Optional[str] = None
    asked_at: str
    trace: list[dict[str, Any]]
    ungrounded_numbers: list[str] = []    # numbers in the answer that no tool result supports
