import { useState } from "react";
import { useWidth } from "../hooks";
import { fmt, niceMax, shortNum } from "../format";
import type { WeekPoint } from "../types";

interface Props {
  series: WeekPoint[];
  title: string;
  showPromos: boolean;
  showTable: boolean;
}

const H = 300;
const M = { l: 52, r: 14, t: 14, b: 30 };

/** Weekly units against the expected range, with promotion weeks shaded and anomalies marked. */
export default function SalesChart({ series, title, showPromos, showTable }: Props) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  const W = Math.max(320, width);
  const n = series.length;
  const raw = Math.max(...series.map((w) => Math.max(w.units, w.hi ?? 0))) * 1.05;
  const ymax = niceMax(raw);
  const bw = (W - M.l - M.r) / n;
  const x = (i: number) => M.l + (i + 0.5) * bw;
  const y = (v: number) => M.t + (1 - v / ymax) * (H - M.t - M.b);
  const withBase = series.map((w, i) => ({ w, i })).filter(({ w }) => w.lo !== null && w.hi !== null && w.baseline !== null);
  const band = withBase.length
    ? "M" + withBase.map(({ w, i }) => `${x(i)},${y(w.hi!)}`).join("L") + "L" +
      [...withBase].reverse().map(({ w, i }) => `${x(i)},${y(Math.max(0, w.lo!))}`).join("L") + "Z"
    : "";
  const baseLine = withBase.length ? "M" + withBase.map(({ w, i }) => `${x(i)},${y(w.baseline!)}`).join("L") : "";
  const line = "M" + series.map((w, i) => `${x(i)},${y(w.units)}`).join("L");
  const labelEvery = (n > 13 ? 4 : 2) * (W < 560 ? 2 : 1);
  const anomalies = series.filter((w) => w.anomaly).length;
  const h = hover !== null ? series[hover] : undefined;

  const pick = (clientX: number, rect: DOMRect) => {
    const px = ((clientX - rect.left) * W) / rect.width;
    setHover(Math.max(0, Math.min(n - 1, Math.round((px - M.l) / bw - 0.5))));
  };

  if (showTable) {
    return (
      <div className="table-wrap" ref={ref}>
        <table>
          <caption className="sr-only">{title}</caption>
          <thead>
            <tr><th>Week commencing</th><th>Units</th><th>Expected range</th><th>z</th><th>Flag</th></tr>
          </thead>
          <tbody>
            {series.map((w) => (
              <tr key={w.week_start}>
                <td>{w.label}</td>
                <td className="num">{fmt(w.units)}</td>
                <td className="num">{w.lo !== null && w.hi !== null ? `${fmt(Math.max(0, w.lo))}–${fmt(w.hi)}` : "–"}</td>
                <td className="num">{w.z !== null ? w.z.toFixed(1) : "–"}</td>
                <td>{w.anomaly ? "Anomaly" : w.promotion_discount_pct ? `Promotion, ${w.promotion_discount_pct}% off` : ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  }

  return (
    <div className="chart" ref={ref}>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        width="100%"
        height={H}
        role="img"
        aria-label={`${title}: ${n} weeks, ${anomalies} unusual week${anomalies === 1 ? "" : "s"} flagged. Use the table view for every value.`}
        tabIndex={0}
        onKeyDown={(e) => {
          if (e.key === "ArrowRight") setHover((v) => Math.min(n - 1, (v ?? -1) + 1));
          else if (e.key === "ArrowLeft") setHover((v) => Math.max(0, (v ?? n) - 1));
          else if (e.key === "Escape") setHover(null);
        }}
        onBlur={() => setHover(null)}
      >
        {[0, 1, 2, 3, 4].map((k) => {
          const v = (ymax * k) / 4;
          return (
            <g key={k} className="axis">
              <line x1={M.l} x2={W - M.r} y1={y(v)} y2={y(v)} className={k ? "grid" : "baseline-rule"} />
              <text x={M.l - 8} y={y(v) + 3} textAnchor="end">{shortNum(v)}</text>
            </g>
          );
        })}
        {showPromos && series.map((w, i) => w.promotion_discount_pct ? (
          <g key={`p${i}`}>
            <rect x={x(i) - bw / 2 + 1} y={M.t} width={Math.max(1, bw - 2)} height={H - M.t - M.b} className="promo-band" />
            <text x={x(i)} y={M.t + 10} textAnchor="middle" className="promo-label">PROMO</text>
          </g>
        ) : null)}
        {band && <path d={band} className="expected-band" />}
        {baseLine && <path d={baseLine} className="expected-line" />}
        <path d={line} className="units-line" />
        {series.map((w, i) => w.anomaly ? (
          <g key={`a${i}`}>
            <circle cx={x(i)} cy={y(w.units)} r={6} className="anomaly-dot" />
            {!series[i - 1]?.anomaly && (
              <text x={x(i)} y={y(w.units) + (w.baseline !== null && w.units < w.baseline ? 20 : -11)} textAnchor="middle" className="anomaly-label">
                ▲ ANOMALY
              </text>
            )}
          </g>
        ) : null)}
        <circle cx={x(n - 1)} cy={y(series[n - 1]?.units ?? 0)} r={4} className="end-dot" />
        {series.map((w, i) => (i % labelEvery === 0 && n - 1 - i >= labelEvery / 2) || i === n - 1 ? (
          <text key={`x${i}`} x={x(i)} y={H - 9} textAnchor="middle" className="axis">{w.label}</text>
        ) : null)}
        {h && hover !== null && (
          <g pointerEvents="none">
            <line x1={x(hover)} x2={x(hover)} y1={M.t} y2={H - M.b} className="crosshair" />
            <circle cx={x(hover)} cy={y(h.units)} r={5} className="hover-dot" />
          </g>
        )}
        <rect
          x={M.l} y={M.t} width={W - M.l - M.r} height={H - M.t - M.b} fill="transparent"
          onPointerMove={(e) => pick(e.clientX, (e.currentTarget.ownerSVGElement as SVGSVGElement).getBoundingClientRect())}
          onPointerLeave={() => setHover(null)}
        />
      </svg>
      {h && hover !== null && (
        <div className="tooltip" style={{ left: `${Math.min((x(hover) / W) * 100, 78)}%` }} role="status">
          <span>w/c {h.label}</span>
          <b>{fmt(h.units)} units</b>
          {h.lo !== null && h.hi !== null && h.z !== null
            ? <span>expected {fmt(Math.max(0, h.lo))}–{fmt(h.hi)} · z = {h.z.toFixed(1)}</span>
            : <span>building baseline</span>}
          {h.anomaly && <span className="tip-flag">▲ Anomaly</span>}
          {h.promotion_discount_pct && <span className="tip-flag">Promotion, {h.promotion_discount_pct}% off</span>}
        </div>
      )}
    </div>
  );
}
