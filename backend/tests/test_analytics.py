import pandas as pd
from sqlalchemy import text

from observatory import analytics, db


def test_overview_covers_every_product_and_ranks_insights():
    o = analytics.overview()
    assert len(o.products) == 12 and len(o.weeks) == 26
    priorities = [i.priority for i in o.insights]
    assert priorities == sorted(priorities, reverse=True)
    assert o.customers_active_last13 > 3000


def test_weekly_units_match_the_transactions():
    r = analytics.product_report("oat")
    with db.get_engine().connect() as c:
        total = c.execute(text("SELECT SUM(quantity) FROM basket_items WHERE product_id = 'oat'")).scalar()
    assert sum(w.units for w in r.series) == total


