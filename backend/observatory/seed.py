"""Write the synthetic dataset into the database.

Running it again replaces the generated data (catalogue, calendar, customers,
baskets, ground truth) but keeps the Ask-the-data history.
"""
from __future__ import annotations

from sqlalchemy import delete, insert

from .db import session_scope
from .orm import (Basket, BasketItem, Category, Customer, Product, Promotion, SyntheticCustomerArchetype,
                  SyntheticEvent, Week)
from .synthetic import CATEGORIES, PRODUCTS, SEED, generate

BATCH = 5000


def _bulk(s, model, rows):
    for i in range(0, len(rows), BATCH):
        s.execute(insert(model), rows[i:i + BATCH])


def seed(seed: int = SEED) -> dict[str, int]:
    d = generate(seed)
    with session_scope() as s:
        # children first, so foreign keys are never left dangling
        for model in (BasketItem, Basket, SyntheticCustomerArchetype, SyntheticEvent, Promotion,
                      Customer, Product, Category, Week):
            s.execute(delete(model))
        _bulk(s, Week, [{"week_start": w, "week_index": i} for i, w in enumerate(d.weeks)])
        _bulk(s, Category, [{"id": i + 1, "name": c} for i, c in enumerate(CATEGORIES)])
        cat_id = {c: i + 1 for i, c in enumerate(CATEGORIES)}
        _bulk(s, Product, [{"id": p.id, "sku": p.sku, "name": p.name, "category_id": cat_id[p.category],
                            "base_price": p.price} for p in PRODUCTS])
        _bulk(s, Customer, d.customers)
        _bulk(s, SyntheticCustomerArchetype, d.archetypes)
        _bulk(s, Promotion, d.promotions)
        _bulk(s, SyntheticEvent, d.events)
        _bulk(s, Basket, d.baskets)
        _bulk(s, BasketItem, d.items)
    return {"weeks": len(d.weeks), "products": len(PRODUCTS), "customers": len(d.customers),
            "promotions": len(d.promotions), "baskets": len(d.baskets), "basket_items": len(d.items),
            "synthetic_events": len(d.events)}
