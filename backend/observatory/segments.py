"""Customer segmentation: Ward hierarchical clustering on purchase behaviour.

Features (one row per customer who shopped at least twice in the 26 weeks):
    visits_per_week   baskets / weeks                (log, then standardised)
    units_per_visit   units bought per basket        (log, then standardised)
    spend_per_visit   £ per basket                   (log, then standardised)
    promo_share       share of units bought on promotion
    share_<category>  share of units in each of the 6 categories
    weeks_since_last  recency

The share features are shrunk toward the overall average in proportion to how
little a customer bought: (units in category + SHRINK x overall share) /
(units + SHRINK). Without it, someone who bought three loaves looks "100%
bakery", and low-volume customers splinter into noise clusters.

Ward linkage merges the pair of clusters that least increases within-cluster
variance. The number of segments k is chosen from 3..8 by the mean silhouette
score on a fixed sample (silhouette needs all pairwise distances). Segment
names come from simple rules on how each segment differs from the average.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import dendrogram, fcluster, linkage
from scipy.spatial.distance import pdist, squareform
from sqlalchemy import select

from .analytics import data_version
from .db import get_engine
from .models import Segment, Segmentation
from .orm import Basket, BasketItem, Category, Product, SyntheticCustomerArchetype, Week

K_RANGE = range(3, 9)
SILHOUETTE_SAMPLE = 2000
MIN_VISITS = 2
SHRINK = 6.0
CATS = {"Dairy alternatives": "share_dairy_alt", "Bakery": "share_bakery", "Soft drinks": "share_soft_drinks",
        "Frozen": "share_frozen", "Dairy": "share_dairy", "Meat-free": "share_meat_free"}
LABELS = {"visits_per_week": "Trips per week", "units_per_visit": "Units per trip", "spend_per_visit": "Spend per trip (£)",
          "promo_share": "Share of units on promotion", "weeks_since_last": "Weeks since last trip",
          "share_dairy_alt": "Dairy alternatives", "share_bakery": "Bakery", "share_soft_drinks": "Soft drinks",
          "share_frozen": "Frozen", "share_dairy": "Dairy", "share_meat_free": "Meat-free"}
FEATURES = list(LABELS)


def customer_features(lines: pd.DataFrame | None = None, n_weeks: int | None = None) -> pd.DataFrame:
    """Features per customer. `lines` (customer_id, basket_id, week_index, category, quantity,
    unit_price, on_promotion) can be passed in directly; by default it's read from the database."""
    if lines is None:
        lines, n_weeks = _lines_from_db()
    return _features(lines, n_weeks)


def _lines_from_db() -> tuple[pd.DataFrame, int]:
    with get_engine().connect() as c:
        lines = pd.read_sql(select(Basket.customer_id, Basket.id.label("basket_id"), Week.week_index,
                                   Category.name.label("category"), BasketItem.quantity, BasketItem.unit_price,
                                   BasketItem.on_promotion)
                            .join(Basket, BasketItem.basket_id == Basket.id)
                            .join(Week, Basket.week_start == Week.week_start)
                            .join(Product, BasketItem.product_id == Product.id)
                            .join(Category, Product.category_id == Category.id), c)
        n_weeks = len(c.execute(select(Week.week_index)).fetchall())
    return lines, n_weeks


def _features(lines: pd.DataFrame, n_weeks: int) -> pd.DataFrame:
    lines = lines.copy()
    lines["spend"] = lines["quantity"] * lines["unit_price"].astype(float)
    lines["promo_units"] = lines["quantity"] * lines["on_promotion"].astype(int)
    g = lines.groupby("customer_id")
    f = pd.DataFrame({
        "visits": g["basket_id"].nunique(),
        "units": g["quantity"].sum(),
        "spend": g["spend"].sum(),
        "promo_units": g["promo_units"].sum(),
        "last_week": g["week_index"].max(),
    })
    f = f[f["visits"] >= MIN_VISITS]
    f["visits_per_week"] = f["visits"] / n_weeks
    f["units_per_visit"] = f["units"] / f["visits"]
    f["spend_per_visit"] = f["spend"] / f["visits"]
    f["promo_share"] = f["promo_units"] / f["units"]
    f["weeks_since_last"] = n_weeks - 1 - f["last_week"]
    cat = lines.pivot_table(index="customer_id", columns="category", values="quantity", aggfunc="sum", fill_value=0)
    for name, col in CATS.items():
        f[col] = (cat[name] if name in cat else 0).reindex(f.index).fillna(0) / f["units"]
    for col in [*CATS.values(), "promo_share"]:
        prior = (f[col] * f["units"]).sum() / f["units"].sum()
        f[col] = (f[col] * f["units"] + SHRINK * prior) / (f["units"] + SHRINK)
    return f[FEATURES]


def _standardise(f: pd.DataFrame) -> np.ndarray:
    x = f.copy()
    for col in ("visits_per_week", "units_per_visit", "spend_per_visit"):
        x[col] = np.log(x[col])
    x = (x - x.mean()) / x.std(ddof=0)
    return x.to_numpy()


def silhouette(d: np.ndarray, labels: np.ndarray) -> float:
    """Mean silhouette from a square distance matrix."""
    ks = np.unique(labels)
    if len(ks) < 2:
        return 0.0
    mean_to = np.stack([d[:, labels == k].mean(axis=1) for k in ks], axis=1)    # n x k
    own = np.searchsorted(ks, labels)
    sizes = np.array([(labels == k).sum() for k in ks])
    a = mean_to[np.arange(len(labels)), own] * sizes[own] / np.maximum(sizes[own] - 1, 1)  # exclude self
    mean_to[np.arange(len(labels)), own] = np.inf
    b = mean_to.min(axis=1)
    s = (b - a) / np.maximum(a, b)
    s[sizes[own] == 1] = 0.0
    return float(s.mean())


def adjusted_rand_index(a, b) -> float:
    """Agreement between two labelings, 1 = identical, ~0 = chance."""
    ct = pd.crosstab(pd.Series(list(a)), pd.Series(list(b))).to_numpy()
    comb = lambda n: n * (n - 1) / 2  # noqa: E731
    sum_ij = comb(ct).sum()
    sum_a, sum_b, n = comb(ct.sum(axis=1)).sum(), comb(ct.sum(axis=0)).sum(), comb(ct.sum())
    expected = sum_a * sum_b / n
    top = (sum_a + sum_b) / 2
    return float((sum_ij - expected) / (top - expected)) if top != expected else 1.0


def _name(lift: dict[str, float], profile: dict[str, float]) -> tuple[str, str]:
    cats = {k: v for k, v in lift.items() if k.startswith("share_")}
    top = max(cats, key=cats.get)
    if lift["promo_share"] >= 1.8:
        name = "Promotion seekers"
    elif lift["visits_per_week"] <= 0.55:
        name = "Occasional shoppers"
    elif lift["share_dairy_alt"] >= 1.6 and lift["share_meat_free"] >= 1.6:
        name = "Plant-based regulars"
    elif top == "share_soft_drinks" and cats[top] >= 1.6:
        name = "Coffee and drinks on the go"
    elif lift["units_per_visit"] >= 1.2 and max(lift["share_bakery"], lift["share_dairy"], lift["share_frozen"]) >= 1.2:
        name = "Family weekly shop"
    else:
        name = f"{LABELS[top]} buyers"
    bits = [f"{profile['visits_per_week']:.2f} trips a week ({lift['visits_per_week']:.1f}x average)",
            f"{profile['units_per_visit']:.1f} units per trip",
            f"{profile['promo_share'] * 100:.0f}% of units on promotion"]
    leaders = sorted(cats, key=cats.get, reverse=True)[:2]
    bits.append("buys " + " and ".join(f"{LABELS[c].lower()} ({profile[c] * 100:.0f}% of units)" for c in leaders))
    return name, "; ".join(bits).capitalize() + "."


@lru_cache(maxsize=2)
def _segment(version: tuple) -> tuple[Segmentation, pd.Series]:
    return segment_features(customer_features())


def segment_features(f: pd.DataFrame) -> tuple[Segmentation, pd.Series]:
    x = _standardise(f)
    z = linkage(x, method="ward")
    rng = np.random.default_rng(0)
    sample = np.sort(rng.choice(len(x), size=min(SILHOUETTE_SAMPLE, len(x)), replace=False))
    d = squareform(pdist(x[sample]))
    scores = {k: silhouette(d, fcluster(z, k, criterion="maxclust")[sample]) for k in K_RANGE}
    k = max(scores, key=scores.get)
    labels = fcluster(z, k, criterion="maxclust")
    # order segments by size, largest first
    order = pd.Series(labels).value_counts().index.tolist()
    relabel = {old: new + 1 for new, old in enumerate(order)}
    labels = np.array([relabel[l] for l in labels])
    overall = f.mean()
    segments, used = [], {}
    for sid in range(1, k + 1):
        members = f[labels == sid]
        prof = members.mean()
        lift = (prof / overall.replace(0, np.nan)).fillna(0)
        name, desc = _name(lift.to_dict(), prof.to_dict())
        used[name] = used.get(name, 0) + 1
        if used[name] > 1:
            name = f"{name} {used[name]}"
        segments.append(Segment(id=sid, name=name, description=desc, size=int(len(members)),
                                share=round(len(members) / len(f), 4),
                                profile={c: round(float(prof[c]), 4) for c in FEATURES},
                                lift_vs_all={c: round(float(lift[c]), 3) for c in FEATURES}))
    # dendrogram of the top 30 merges; the cut sits between the k-th and (k-1)-th highest merge
    tree = dendrogram(z, truncate_mode="lastp", p=30, no_plot=True)
    heights = np.sort(z[:, 2])
    cut = float((heights[-k] + heights[-(k - 1)]) / 2)
    seg = Segmentation(k=k, customers=len(f), method="Ward hierarchical clustering, standardised features",
                       features=FEATURES, feature_labels=LABELS, silhouette=round(scores[k], 4),
                       silhouette_by_k={kk: round(v, 4) for kk, v in scores.items()}, segments=segments,
                       dendrogram={"icoord": tree["icoord"], "dcoord": tree["dcoord"], "leaves": tree["ivl"]},
                       cut_height=round(cut, 3))
    return seg, pd.Series(labels, index=f.index, name="segment")


def segmentation() -> Segmentation:
    return _segment(data_version())[0]


def customer_segments() -> pd.Series:
    return _segment(data_version())[1]


def archetype_agreement() -> dict:
    """How well the segments recover the shopper types the data was generated from."""
    seg = customer_segments()
    with get_engine().connect() as c:
        truth = pd.read_sql(select(SyntheticCustomerArchetype.customer_id, SyntheticCustomerArchetype.archetype), c)
    truth = truth.set_index("customer_id")["archetype"].reindex(seg.index)
    names = {s.id: s.name for s in segmentation().segments}
    table = pd.crosstab(seg.map(names), truth)
    return {"adjusted_rand_index": round(adjusted_rand_index(seg, truth), 4),
            "customers": int(len(seg)),
            "crosstab": {r: {c: int(v) for c, v in row.items()} for r, row in table.iterrows()}}
