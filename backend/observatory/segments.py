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


