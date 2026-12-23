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


