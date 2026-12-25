import type { Segmentation } from "../types";

// Diverging scale (validated with the dataviz palette checks on the sheet and paper surfaces):
// more than average -> warm pole, less -> cool pole, the neutral sheet colour at "same as average".
const WARM = [0xb3, 0x44, 0x1c];
const COOL = [0x2b, 0x66, 0xa8];
const MID = [0xe1, 0xdf, 0xd6];
const LIMIT = 1.5; // |log2 lift| at which a cell reaches full colour (2.8x or 0.35x)

function cellColour(lift: number): { bg: string; ink: string } {
  const t = Math.max(-1, Math.min(1, Math.log2(Math.max(lift, 1e-6)) / LIMIT));
  const pole = t >= 0 ? WARM : COOL;
  const a = Math.abs(t);
  const rgb = MID.map((m, i) => Math.round(m + ((pole[i] ?? m) - m) * a));
  const [r, g, b] = rgb.map((c) => c / 255).map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  const lum = 0.2126 * (r ?? 0) + 0.7152 * (g ?? 0) + 0.0722 * (b ?? 0);
  return { bg: `rgb(${rgb.join(",")})`, ink: lum < 0.28 ? "#fff" : "var(--ink)" };
}

const SHOW = ["visits_per_week", "units_per_visit", "spend_per_visit", "promo_share", "share_dairy_alt", "share_bakery",
  "share_soft_drinks", "share_frozen", "share_dairy", "share_meat_free"];

/** Each segment's average on each feature, relative to all customers (1.0x = same as average). */
export default function ProfileHeatmap({ seg }: { seg: Segmentation }) {
  return (
    <div className="table-wrap heat-wrap">
      <table className="heat">
        <caption className="sr-only">Segment profiles relative to the average customer</caption>
        <thead>
          <tr>
            <th scope="col">Segment</th>
            {SHOW.map((f) => <th scope="col" key={f}>{seg.feature_labels[f]}</th>)}
          </tr>
        </thead>
        <tbody>
          {seg.segments.map((s) => (
            <tr key={s.id}>
              <th scope="row">{s.name}</th>
              {SHOW.map((f) => {
                const lift = s.lift_vs_all[f] ?? 1;
                const { bg, ink } = cellColour(lift);
                return (
                  <td key={f} style={{ background: bg, color: ink }} title={`${s.name}, ${seg.feature_labels[f]}: ${lift.toFixed(2)}x the average`}>
                    {lift.toFixed(1)}×
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
      <div className="heat-key" aria-hidden="true">
        <span>less than average</span>
        <i style={{ background: cellColour(0.35).bg }} />
        <i style={{ background: cellColour(0.6).bg }} />
        <i style={{ background: cellColour(1).bg }} />
        <i style={{ background: cellColour(1.6).bg }} />
        <i style={{ background: cellColour(2.8).bg }} />
        <span>more than average</span>
      </div>
    </div>
  );
}
