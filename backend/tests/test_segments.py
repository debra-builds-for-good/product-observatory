import numpy as np
from scipy.spatial.distance import pdist, squareform

from observatory import segments


def test_silhouette_on_obvious_clusters():
    rng = np.random.default_rng(0)
    x = np.vstack([rng.normal(0, 0.1, (30, 2)), rng.normal(5, 0.1, (30, 2))])
    labels = np.array([1] * 30 + [2] * 30)
    assert segments.silhouette(squareform(pdist(x)), labels) > 0.9
    assert segments.silhouette(squareform(pdist(x)), rng.permutation(labels)) < 0.1


def test_adjusted_rand_index():
    a = [1, 1, 2, 2, 3, 3]
    assert segments.adjusted_rand_index(a, a) == 1.0
    assert segments.adjusted_rand_index(a, ["x", "x", "y", "y", "z", "z"]) == 1.0     # names don't matter
    assert segments.adjusted_rand_index([1, 2, 1, 2, 1, 2], a) < 0.1


def test_segmentation_recovers_the_shopper_types():
    s = segments.segmentation()
    assert 4 <= s.k <= 6 and sum(g.size for g in s.segments) == s.customers
    names = {g.name for g in s.segments}
    assert {"Family weekly shop", "Plant-based regulars", "Coffee and drinks on the go"} <= names
    assert segments.archetype_agreement()["adjusted_rand_index"] > 0.6


def test_shrinkage_pulls_low_volume_customers_toward_the_average():
    f = segments.customer_features()
    shares = f[[c for c in f if c.startswith("share_")]]
    assert ((shares > 0) & (shares < 1)).all().all()            # nobody is exactly 0% or 100% of a category
    assert np.allclose(shares.sum(axis=1), 1.0)


def test_dendrogram_and_cut():
    s = segments.segmentation()
    assert len(s.dendrogram["icoord"]) == 29 and s.cut_height > 0
