import { useWidth } from "../hooks";
import { niceMax } from "../format";
import type { Segmentation } from "../types";

const H = 240;
const M = { l: 40, r: 10, t: 10, b: 34 };

/** The top 30 merges of the Ward tree, with the cut that produced the segments. */
export default function Dendrogram({ seg }: { seg: Segmentation }) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const W = Math.max(320, width);
  const { icoord, dcoord, leaves } = seg.dendrogram;
  const xmax = leaves.length * 10;
  const ymax = niceMax(Math.max(...dcoord.flat()) * 1.02);
  const x = (v: number) => M.l + (v / xmax) * (W - M.l - M.r);
  const y = (v: number) => M.t + (1 - v / ymax) * (H - M.t - M.b);
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((k) => k * ymax);
  return (
    <div className="chart" ref={ref}>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" height={H} role="img"
           aria-label={`Clustering tree of ${seg.customers} customers; cutting it at height ${seg.cut_height.toFixed(1)} gives ${seg.k} segments.`}>
        {ticks.map((t) => (
          <g key={t} className="axis">
            <line x1={M.l} x2={W - M.r} y1={y(t)} y2={y(t)} className={t ? "grid" : "baseline-rule"} />
            <text x={M.l - 6} y={y(t) + 3} textAnchor="end">{Math.round(t)}</text>
          </g>
        ))}
        {icoord.map((xs, i) => {
          const ys = dcoord[i] ?? [];
          const d = xs.map((xv, k) => `${k ? "L" : "M"}${x(xv)},${y(ys[k] ?? 0)}`).join("");
          return <path key={i} d={d} className="tree" />;
        })}
        <line x1={M.l} x2={W - M.r} y1={y(seg.cut_height)} y2={y(seg.cut_height)} className="cut" />
        <text x={W - M.r} y={y(seg.cut_height) - 5} textAnchor="end" className="cut-label">cut → {seg.k} segments</text>
        {leaves.map((l, i) => (i % Math.ceil(leaves.length / Math.max(6, Math.floor(W / 46))) === 0 ? (
          <text key={i} x={x(i * 10 + 5)} y={H - 18} textAnchor="middle" className="axis leaf">{l.replace(/[()]/g, "")}</text>
        ) : null))}
        <text x={M.l} y={H - 4} className="axis">customers in each branch (top of the tree only)</text>
      </svg>
    </div>
  );
}
