import { useWidth } from "../hooks";
import { pct } from "../format";
import type { ProductSummary } from "../types";

interface Props {
  products: ProductSummary[];
  selected: string;
  onSelect: (id: string) => void;
}

const ROW = 30;
const M = { l: 190, r: 16, t: 6, b: 26 };

function verdict(p: ProductSummary): string {
  if (p.lift_lo === null || p.lift_hi === null) return "no promotions";
  if (p.lift_lo > 0) return "worked";
  if (p.lift_hi < 0) return "backfired";
  return "inconclusive";
}

/** Average promotion uplift per product with its 95% interval. A bar crossing 0% is inconclusive. */
export default function UpliftChart({ products, selected, onSelect }: Props) {
  const [ref, width] = useWidth<HTMLDivElement>(460);
  const rows = products.filter((p) => p.lift !== null);
  const W = Math.max(320, width);
  const H = M.t + M.b + ROW * rows.length;
  const lo = Math.min(-0.2, ...rows.map((p) => p.lift_lo ?? 0));
  const hi = Math.max(0.6, ...rows.map((p) => p.lift_hi ?? 0));
  const x = (v: number) => M.l + ((v - lo) / (hi - lo)) * (W - M.l - M.r);
  const ticks = [-0.2, 0, 0.2, 0.4, 0.6, 0.8].filter((t) => t >= lo - 1e-9 && t <= hi + 1e-9 && (W >= 420 || t >= 0));
  return (
    <div className="chart" ref={ref}>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" height={H} role="group" aria-label="Promotion uplift by product with 95% intervals">
        {ticks.map((t) => (
          <g key={t} className="axis">
            <line x1={x(t)} x2={x(t)} y1={M.t} y2={H - M.b} className={t === 0 ? "baseline-rule" : "grid"} />
            <text x={x(t)} y={H - 8} textAnchor="middle">{t === 0 ? "0%" : pct(t, 0)}</text>
          </g>
        ))}
        {rows.map((p, k) => {
          const cy = M.t + ROW * k + ROW / 2;
          const on = p.id === selected;
          const v = verdict(p);
          const solid = v === "worked" || v === "backfired";
          return (
            <g
              key={p.id}
              className={`uplift-row ${on ? "is-on" : ""}`}
              role="button"
              tabIndex={0}
              aria-pressed={on}
              aria-label={`${p.name}: ${pct(p.lift!, 0)}, 95% interval ${pct(p.lift_lo!, 0)} to ${pct(p.lift_hi!, 0)}, ${v}`}
              onClick={() => onSelect(p.id)}
              onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), onSelect(p.id))}
            >
              <rect x={0} y={cy - ROW / 2} width={W} height={ROW} className="row-hit" />
              <text x={M.l - 10} y={cy + 4} textAnchor="end" className="row-label">
                {p.name.length > 26 ? `${p.name.slice(0, 25)}…` : p.name}
              </text>
              <line x1={x(p.lift_lo!)} x2={x(p.lift_hi!)} y1={cy} y2={cy} className={`ci ${solid ? "" : "is-faint"}`} />
              <circle cx={x(p.lift!)} cy={cy} r={5} className={`ci-dot ${solid ? "" : "is-open"}`} />
              <title>{`${p.name}: ${pct(p.lift!, 0)} (95% CI ${pct(p.lift_lo!, 0)} to ${pct(p.lift_hi!, 0)}), ${v}`}</title>
            </g>
          );
        })}
      </svg>
    </div>
  );
}
