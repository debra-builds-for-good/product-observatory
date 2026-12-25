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

export interface Segment {
  id: number;
  name: string;
  description: string;
  size: number;
  share: number;
  profile: Record<string, number>;
  lift_vs_all: Record<string, number>;
}

export interface Segmentation {
  k: number;
  customers: number;
  method: string;
  features: string[];
  feature_labels: Record<string, string>;
  silhouette: number;
  silhouette_by_k: Record<string, number>;
  segments: Segment[];
  dendrogram: { icoord: number[][]; dcoord: number[][]; leaves: string[] };
  cut_height: number;
}

export interface ToolCall {
  step: number;
  tool: string;
  input: Record<string, unknown>;
  result: unknown;
}

export interface AskResponse {
  id: number;
  question: string;
  answer: string;
  mode: "claude" | "offline";
  model: string | null;
  asked_at: string;
  trace: ToolCall[];
  ungrounded_numbers: string[];
}

export interface Health {
  ok: boolean;
  database: string;
  database_backend: string;
  llm_available: boolean;
  model: string;
}

export interface MethodScore {
  planted_events: number;
  detected: number;
  missed: { product: string; week: string }[];
  false_alarms: { product: string; week: string }[];
  normal_weeks_tested: number;
  recall: number | null;
  false_alarms_per_100_weeks: number | null;
  promo_verdicts_correct: number;
  promo_verdicts_total: number;
}

export interface BenchmarkScore {
  recall: number;
  false_alarms_per_100_weeks: number;
  promo_verdict_accuracy: number;
  planted_events: number;
  normal_weeks_tested: number;
}

export interface Evaluation {
  dataset: string;
  anomaly_and_promotion: { prototype: MethodScore; current: MethodScore };
  segmentation: {
    adjusted_rand_index: number;
    customers: number;
    k: number;
    silhouette: number;
    crosstab: Record<string, Record<string, number>>;
  };
  benchmark: {
    generated_at: string;
    seeds: number[];
    anomaly_and_promotion: { prototype: BenchmarkScore; current: BenchmarkScore };
    segmentation: {
      mean_adjusted_rand_index: number;
      min_adjusted_rand_index: number;
      k_chosen: Record<string, number>;
      true_shopper_types: number;
    };
  } | null;
}
