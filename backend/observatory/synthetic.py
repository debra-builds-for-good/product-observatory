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


@dataclass(frozen=True)
class ProductSpec:
    id: str
    sku: str
    name: str
    category: str
    price: float
    share: float                       # how often a shopper who buys the category picks this product
    trend: float = 0.0                 # change in demand per week (0.01 = +1% a week)
    season: float = 0.0                # summer peak size (0.3 = +/-15% around the mean)
    promos: dict[int, tuple[int, float]] = field(default_factory=dict)   # week -> (discount %, base uplift)
    events: dict[int, tuple[str, float]] = field(default_factory=dict)   # week -> (kind, demand multiplier)


PRODUCTS: list[ProductSpec] = [
    ProductSpec("oat", "DA-001", "Oat Drink 1L", "Dairy alternatives", 1.80, 0.60, trend=0.012,
                promos={6: (25, 0.32), 19: (25, 0.30)}),
    ProductSpec("almond", "DA-002", "Almond Drink 1L", "Dairy alternatives", 1.95, 0.40,
                promos={15: (20, 0.22)}),
    ProductSpec("sour", "BK-001", "Sourdough Loaf 800g", "Bakery", 2.50, 0.45, trend=0.001,
                promos={9: (15, 0.18)}, events={17: ("stock_out", 0.42)}),
    ProductSpec("wholemeal", "BK-002", "Wholemeal Loaf 800g", "Bakery", 1.40, 0.55),
    ProductSpec("cold", "SD-001", "Cold Brew Coffee 4x250ml", "Soft drinks", 4.50, 0.50, trend=-0.004,
                season=0.28, promos={3: (30, 0.40), 12: (30, 0.36)}),
    ProductSpec("sparkling", "SD-002", "Sparkling Water 6x500ml", "Soft drinks", 2.20, 0.50, season=0.35,
                promos={10: (20, 0.25)}),
    ProductSpec("berry", "FZ-001", "Frozen Mixed Berries 500g", "Frozen", 2.75, 0.45, trend=0.002,
                promos={14: (20, 0.02), 22: (20, 0.0)}),
    ProductSpec("peas", "FZ-002", "Garden Peas 1kg", "Frozen", 1.60, 0.55,
                promos={7: (25, 0.20)}, events={24: ("stock_out", 0.40), 25: ("stock_out", 0.45)}),
    ProductSpec("yog", "DY-001", "Greek Yogurt 500g", "Dairy", 2.10, 0.50, trend=0.003,
                promos={8: (20, 0.22)}, events={21: ("viral_spike", 1.62), 22: ("viral_spike", 1.25)}),
    ProductSpec("cheddar", "DY-002", "Mature Cheddar 400g", "Dairy", 3.40, 0.50, trend=0.004,
                promos={13: (25, 0.28)}),
    ProductSpec("mince", "MF-001", "Plant-based Mince 400g", "Meat-free", 3.00, 0.55, trend=-0.011,
                promos={11: (25, 0.26), 20: (25, 0.28)}),
    ProductSpec("sausage", "MF-002", "Veggie Sausages 6 pack", "Meat-free", 2.80, 0.45, trend=-0.003,
                promos={16: (20, 0.24)}),
]


@dataclass(frozen=True)
class Archetype:
    name: str
    share: float                        # of all customers
    visit: float                        # chance of a shopping trip in a given week
    affinity: dict[str, float]          # chance of buying from each category on a trip
    quantity: float                     # extra units per line (Poisson mean)
    promo_response: float               # multiplies a promotion's uplift


ARCHETYPES: list[Archetype] = [
    Archetype("plant_based", 0.15, 0.72, {"Dairy alternatives": 0.70, "Bakery": 0.30, "Soft drinks": 0.20,
              "Frozen": 0.15, "Dairy": 0.05, "Meat-free": 0.55}, 0.25, 1.0),
    Archetype("family_shop", 0.25, 0.85, {"Dairy alternatives": 0.08, "Bakery": 0.65, "Soft drinks": 0.15,
              "Frozen": 0.45, "Dairy": 0.55, "Meat-free": 0.06}, 0.90, 1.0),
    Archetype("promo_hunter", 0.15, 0.45, {"Dairy alternatives": 0.12, "Bakery": 0.18, "Soft drinks": 0.15,
              "Frozen": 0.15, "Dairy": 0.15, "Meat-free": 0.10}, 0.50, 2.0),
    Archetype("coffee_on_the_go", 0.15, 0.70, {"Dairy alternatives": 0.10, "Bakery": 0.25, "Soft drinks": 0.65,
               "Frozen": 0.04, "Dairy": 0.10, "Meat-free": 0.04}, 0.15, 1.0),
    Archetype("occasional", 0.30, 0.16, {"Dairy alternatives": 0.10, "Bakery": 0.30, "Soft drinks": 0.15,
              "Frozen": 0.15, "Dairy": 0.20, "Meat-free": 0.05}, 0.20, 1.2),
]

REGIONS = ["North", "Midlands", "South East", "South West", "London", "Scotland", "Wales"]
AGE_BANDS = ["18-24", "25-34", "35-44", "45-54", "55-64", "65+"]


def week_starts() -> list[date]:
    return [LAST_WEEK - timedelta(weeks=N_WEEKS - 1 - i) for i in range(N_WEEKS)]


def demand_multiplier(p: ProductSpec, week: int) -> float:
    """Underlying demand for a product in a week, before promotions."""
    m = 1.0 + p.trend * week
    if p.season:
        # peaks in high summer (late July / early August, week 10 of the window that starts mid-May)
        m *= 1.0 + 0.5 * p.season * np.cos((week - 10) / N_WEEKS * 2 * np.pi)
    if week in p.events:
        m *= p.events[week][1]
    return m


