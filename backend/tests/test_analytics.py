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


def test_penetration_and_repeat_rate_from_first_principles():
    r = analytics.product_report("mince")
    with db.get_engine().connect() as c:
        df = pd.read_sql(text("""SELECT b.customer_id, w.week_index, i.product_id FROM baskets b
                                 JOIN weeks w ON w.week_start = b.week_start
                                 LEFT JOIN basket_items i ON i.basket_id = b.id"""), c)
    recent = df[df["week_index"] >= 13]
    active = recent["customer_id"].nunique()
    buyers = recent[recent["product_id"] == "mince"].groupby("customer_id")["week_index"].nunique()
    assert r.penetration.recent == round(100 * len(buyers) / active, 2)
    assert r.repeat_rate.recent == round(100 * (buyers >= 2).mean(), 2)


def test_planted_stock_out_is_found_and_explained():
    r = analytics.product_report("sour")
    flagged = [w for w in r.series if w.anomaly]
    assert [w.label for w in flagged] == ["14 Sep"]
    top = r.insights[0]
    assert top.kind == "anomaly" and "supply problem" in top.text and "returned to the normal range" in top.text


def test_ongoing_stock_out_in_the_latest_week_says_check_now():
    r = analytics.product_report("peas")
    assert r.series[-1].anomaly and "latest week" in r.insights[0].text


def test_promotion_verdicts():
    assert analytics.product_report("oat").status.kind == "promo_works"
    berry = analytics.product_report("berry")
    assert berry.lift_lo < 0 < berry.lift_hi and berry.status.kind == "promo_inconclusive"
    assert any("inconclusive" in i.text for i in berry.insights)
    assert analytics.product_report("wholemeal").lift is None


def test_seasonal_products_do_not_produce_anomaly_chains():
    for pid in ("cold", "sparkling"):
        assert analytics.product_report(pid).anomaly_count <= 1


def test_unknown_product():
    import pytest
    with pytest.raises(KeyError):
        analytics.product_report("caviar")
