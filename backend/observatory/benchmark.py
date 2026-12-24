"""Score both methods over many freshly generated datasets.

    python -m observatory.benchmark            20 seeds, writes observatory/data/benchmark.json
    python -m observatory.benchmark --seeds 5

Needs no database: data is generated in memory.
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import datetime, timezone

import pandas as pd

from .evaluation import BENCHMARK_FILE, score_series
from .segments import adjusted_rand_index, customer_features, segment_features
from .stats import PROTOTYPE
from .synthetic import PRODUCTS, generate

CAT = {p.id: p.category for p in PRODUCTS}


def run(seeds: list[int]) -> dict:
    totals = {name: defaultdict(float) for name in ("prototype", "current")}
    aris, ks = [], []
    for seed in seeds:
        d = generate(seed)
        widx = {w: i for i, w in enumerate(d.weeks)}
        bweek = {b["id"]: widx[b["week_start"]] for b in d.baskets}
        bcust = {b["id"]: b["customer_id"] for b in d.baskets}
        units = {p.id: [0] * len(d.weeks) for p in PRODUCTS}
        for it in d.items:
            units[it["product_id"]][bweek[it["basket_id"]]] += it["quantity"]
        promos = {p.id: set(p.promos) for p in PRODUCTS}
        planted = {(p.id, w) for p in PRODUCTS for w in p.events}
        for name, method in (("prototype", PROTOTYPE), ("current", {})):
            r = score_series(units, promos, planted, method)
            t = totals[name]
            t["planted"] += r["planted_events"]; t["detected"] += r["detected"]
            t["false_alarms"] += len(r["false_alarms"]); t["tested"] += r["normal_weeks_tested"]
            t["verdict_ok"] += r["promo_verdicts_correct"]; t["verdict_n"] += r["promo_verdicts_total"]
        lines = pd.DataFrame([{"customer_id": bcust[i["basket_id"]], "basket_id": i["basket_id"],
                               "week_index": bweek[i["basket_id"]], "category": CAT[i["product_id"]],
                               "quantity": i["quantity"], "unit_price": i["unit_price"],
                               "on_promotion": i["on_promotion"]} for i in d.items])
        seg, labels = segment_features(customer_features(lines, len(d.weeks)))
        truth = pd.Series({a["customer_id"]: a["archetype"] for a in d.archetypes}).reindex(labels.index)
        aris.append(adjusted_rand_index(labels, truth)); ks.append(seg.k)
    summary = {name: {"recall": round(t["detected"] / t["planted"], 4),
                      "false_alarms_per_100_weeks": round(100 * t["false_alarms"] / t["tested"], 2),
                      "promo_verdict_accuracy": round(t["verdict_ok"] / t["verdict_n"], 4),
                      "planted_events": int(t["planted"]), "normal_weeks_tested": int(t["tested"])}
               for name, t in totals.items()}
    return {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "seeds": seeds,
            "anomaly_and_promotion": summary,
            "segmentation": {"mean_adjusted_rand_index": round(sum(aris) / len(aris), 4),
                             "min_adjusted_rand_index": round(min(aris), 4),
                             "k_chosen": {str(k): ks.count(k) for k in sorted(set(ks))}, "true_shopper_types": 5}}


def main() -> None:
    p = argparse.ArgumentParser(prog="python -m observatory.benchmark")
    p.add_argument("--seeds", type=int, default=20)
    a = p.parse_args()
    result = run(list(range(1, a.seeds + 1)))
    BENCHMARK_FILE.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
