"""Seeded generator for synthetic loyalty-card data.

Nothing here comes from a real retailer or real customers. The generator is a
small simulation: each customer belongs to a shopper archetype that sets how
often they visit and which categories they buy; each product has a weekly
demand multiplier (trend, seasonality, planted events); promotions raise the
chance of buying, much more for promotion-driven shoppers.

Weekly units, penetration and repeat rate are then *measured* from the
generated baskets, exactly as they would be from real transactions.

The same seed always produces the same data.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

import numpy as np

SEED = 2026
N_WEEKS = 26
LAST_WEEK = date(2026, 11, 9)                 # a Monday: the most recent week commencing
N_CUSTOMERS = 5000

CATEGORIES = ["Dairy alternatives", "Bakery", "Soft drinks", "Frozen", "Dairy", "Meat-free"]


