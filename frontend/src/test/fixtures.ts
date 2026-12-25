import type { ProductSummary, Segmentation, WeekPoint } from "../types";

export function week(i: number, over: Partial<WeekPoint> = {}): WeekPoint {
  const base = i >= 5 ? 100 : null;
  return {
    week_start: `2026-05-${String(18 + (i % 10)).padStart(2, "0")}`,
    label: `${i + 1} Jun`,
    units: 100,
    revenue: 250,
    baseline: base,
    lo: base === null ? null : 80,
    hi: base === null ? null : 120,
    z: base === null ? null : 0,
    promotion_discount_pct: null,
    anomaly: false,
    ...over,
  };
}

export const series: WeekPoint[] = Array.from({ length: 26 }, (_, i) =>
  i === 9 ? week(i, { units: 160, promotion_discount_pct: 25 }) :
  i === 17 ? week(i, { units: 40, anomaly: true, z: -8 }) : week(i));

export function product(id: string, lift: [number, number, number] | null, over: Partial<ProductSummary> = {}): ProductSummary {
  return {
    id, sku: id.toUpperCase(), name: `Product ${id}`, category: "Bakery", price: 2, status: null, trend13: 0.05,
    units_last13: 1300, sparkline: [1, 2, 3], anomaly_count: 0, promotion_count: lift ? 1 : 0,
    lift: lift?.[0] ?? null, lift_lo: lift?.[1] ?? null, lift_hi: lift?.[2] ?? null, ...over,
  };
}

export const segmentation: Segmentation = {
  k: 2, customers: 100, method: "Ward", silhouette: 0.3, silhouette_by_k: { "3": 0.2, "4": 0.3 },
  features: ["visits_per_week"], feature_labels: {
    visits_per_week: "Trips per week", units_per_visit: "Units per trip", spend_per_visit: "Spend per trip (£)",
    promo_share: "Share on promotion", share_dairy_alt: "Dairy alternatives", share_bakery: "Bakery",
    share_soft_drinks: "Soft drinks", share_frozen: "Frozen", share_dairy: "Dairy", share_meat_free: "Meat-free",
  },
  segments: [
    { id: 1, name: "Family weekly shop", description: "", size: 60, share: 0.6, profile: {}, lift_vs_all: { visits_per_week: 1.6, share_bakery: 0.5 } },
    { id: 2, name: "Occasional shoppers", description: "", size: 40, share: 0.4, profile: {}, lift_vs_all: { visits_per_week: 0.4 } },
  ],
  dendrogram: { icoord: [[5, 5, 15, 15]], dcoord: [[0, 10, 10, 0]], leaves: ["(60)", "(40)"] },
  cut_height: 5,
};
