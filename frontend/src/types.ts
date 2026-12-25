// Mirrors backend/observatory/models.py. Keep the two in step.

export type Tone = "critical" | "good" | "warning" | "neutral";
export type StatusKind = "anomaly" | "promo_works" | "promo_negative" | "promo_inconclusive";

export interface Status {
  kind: StatusKind;
  label: string;
}

export interface Insight {
  product_id: string;
  product_name: string;
  priority: number;
  kind: "anomaly" | "promotion" | "trend" | "stable";
  tone: Tone;
  text: string;
  weight: number;
}

export interface WeekPoint {
  week_start: string;
  label: string;
  units: number;
  revenue: number;
  baseline: number | null;
  lo: number | null;
  hi: number | null;
  z: number | null;
  promotion_discount_pct: number | null;
  anomaly: boolean;
}

export interface PeriodPair {
  recent: number;
  prior: number;
}

export interface ProductSummary {
  id: string;
  sku: string;
  name: string;
  category: string;
  price: number;
  status: Status | null;
  trend13: number | null;
  units_last13: number;
  sparkline: number[];
  anomaly_count: number;
  lift: number | null;
  lift_lo: number | null;
  lift_hi: number | null;
  promotion_count: number;
}

export interface ProductReport extends ProductSummary {
  series: WeekPoint[];
  penetration: PeriodPair;
  repeat_rate: PeriodPair;
  insights: Insight[];
}

export interface Overview {
  weeks: string[];
  first_week: string;
  last_week: string;
  customers_active_last13: number;
  baskets_last13: number;
  products: ProductSummary[];
  insights: Insight[];
}

