from datetime import date

from observatory.synthetic import N_WEEKS, PRODUCTS, generate


def test_same_seed_same_data_different_seed_different_data():
    a, b, c = generate(3, n_customers=400), generate(3, n_customers=400), generate(4, n_customers=400)
    assert a.items == b.items and a.baskets == b.baskets
    assert a.items != c.items


def test_shape_and_calendar():
    d = generate(5, n_customers=500)
    assert len(d.weeks) == N_WEEKS and all(w.weekday() == 0 for w in d.weeks)
    assert d.weeks[-1] == date(2026, 11, 9)
    assert {a["archetype"] for a in d.archetypes} == {"plant_based", "family_shop", "promo_hunter", "coffee_on_the_go", "occasional"}
    assert len(d.events) == sum(len(p.events) for p in PRODUCTS)


def test_promotion_lines_are_discounted_and_flagged():
    d = generate(5, n_customers=500)
    price = {p.id: p.price for p in PRODUCTS}
    promo = [i for i in d.items if i["on_promotion"]]
    assert promo and all(i["unit_price"] < price[i["product_id"]] for i in promo)
    assert all(i["unit_price"] == price[i["product_id"]] for i in d.items if not i["on_promotion"])


def test_every_basket_has_items_and_quantities_are_positive():
    d = generate(5, n_customers=500)
    used = {i["basket_id"] for i in d.items}
    assert {b["id"] for b in d.baskets} == used
    assert all(i["quantity"] >= 1 for i in d.items)
