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


