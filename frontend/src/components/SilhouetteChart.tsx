import type { Segmentation } from "../types";

const W = 320;
const H = 150;
const M = { l: 34, r: 8, t: 18, b: 24 };

/** Silhouette score for each candidate number of segments; the highest picks k. */
export default function SilhouetteChart({ seg }: { seg: Segmentation }) {
  const entries = Object.entries(seg.silhouette_by_k).map(([k, v]) => ({ k: Number(k), v }));
  const ymax = Math.max(0.4, ...entries.map((e) => e.v)) * 1.1;
  const bw = (W - M.l - M.r) / entries.length;
  const y = (v: number) => M.t + (1 - v / ymax) * (H - M.t - M.b);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" height={H} role="img" className="sil"
         aria-label={`Silhouette score by number of segments: ${entries.map((e) => `${e.k}: ${e.v.toFixed(2)}`).join(", ")}. ${seg.k} scores highest.`}>
      {[0, 0.1, 0.2, 0.3].filter((t) => t < ymax).map((t) => (
        <g key={t} className="axis">
          <line x1={M.l} x2={W - M.r} y1={y(t)} y2={y(t)} className={t ? "grid" : "baseline-rule"} />
          <text x={M.l - 5} y={y(t) + 3} textAnchor="end">{t.toFixed(1)}</text>
        </g>
      ))}
      {entries.map((e, i) => {
        const on = e.k === seg.k;
        const bx = M.l + i * bw + 3;
        return (
          <g key={e.k}>
            <path
              d={`M${bx},${y(0)}V${y(e.v) + 4}a4,4 0 0 1 4,-4H${bx + bw - 10}a4,4 0 0 1 4,4V${y(0)}Z`}
              className={on ? "bar is-on" : "bar"}
            >
              <title>{`k = ${e.k}: ${e.v.toFixed(3)}`}</title>
            </path>
            {on && <text x={bx + (bw - 6) / 2} y={y(e.v) - 5} textAnchor="middle" className="bar-label">{e.v.toFixed(2)}</text>}
            <text x={bx + (bw - 6) / 2} y={H - 8} textAnchor="middle" className="axis">{e.k}</text>
          </g>
        );
      })}
    </svg>
  );
}
