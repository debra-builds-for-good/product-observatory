export const fmt = (n: number): string => Math.round(n).toLocaleString("en-GB");

/** +12.3% from 0.123 */
export const pct = (x: number, digits = 1): string => `${x > 0 ? "+" : ""}${(x * 100).toFixed(digits)}%`;

/** +2.5 pts from a difference of two percentages */
export const pts = (x: number): string => `${x > 0 ? "+" : ""}${x.toFixed(1)} pts`;

export const gbp = (n: number): string =>
  n.toLocaleString("en-GB", { style: "currency", currency: "GBP", maximumFractionDigits: n >= 1000 ? 0 : 2 });

/** "18 May 2026" from "2026-05-18" */
export const longDate = (iso: string): string =>
  new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });

/** Axis ticks: 0..max in 4 round steps (1, 1.5, 2, 2.5, 3, 4, 5, 6, 7.5 x 10^n), as tight to the data as possible. */
export function niceMax(raw: number, steps = 4): number {
  if (raw <= 0) return steps;
  const p10 = 10 ** Math.floor(Math.log10(raw / steps));
  const step = [1, 1.5, 2, 2.5, 3, 4, 5, 6, 7.5, 10].map((k) => k * p10).find((k) => k * steps >= raw) ?? raw / steps;
  return step * steps;
}

export const shortNum = (v: number): string => (v >= 1000 ? `${+(v / 1000).toFixed(1)}k` : `${v}`);
