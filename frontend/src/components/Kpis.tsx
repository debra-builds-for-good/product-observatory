import { fmt, gbp, pct, pts } from "../format";
import type { ProductReport } from "../types";

export default function Kpis({ p, window }: { p: ProductReport; window: number }) {
  const span = p.series.slice(-window);
  const units = span.reduce((a, w) => a + w.units, 0);
  const revenue = span.reduce((a, w) => a + w.revenue, 0);
  const pen = p.penetration.recent - p.penetration.prior;
  const rep = p.repeat_rate.recent - p.repeat_rate.prior;
  const liftNote =
    p.lift === null ? "no promotions" :
    p.lift_lo! > 0 ? `95% CI ${pct(p.lift_lo!, 0)} to ${pct(p.lift_hi!, 0)}` :
    p.lift_hi! < 0 ? "backfired (CI below 0%)" : "inconclusive (CI spans 0%)";
  return (
    <div className="kpis">
      <div className="kpi">
        <small>Units, last {window} wks</small>
        <b>{fmt(units)}</b>
        <span>{gbp(revenue)} revenue{p.trend13 !== null && window === 13 ? ` · ${pct(p.trend13)} vs prior 13 wks` : ""}</span>
      </div>
      <div className="kpi">
        <small>Customer penetration</small>
        <b>{p.penetration.recent.toFixed(1)}%</b>
        <span>{pts(pen)} vs prior 13 wks</span>
      </div>
      <div className="kpi">
        <small>Repeat rate</small>
        <b>{p.repeat_rate.recent.toFixed(1)}%</b>
        <span>{pts(rep)} vs prior 13 wks</span>
      </div>
      <div className="kpi">
        <small>Avg promotion uplift</small>
        <b>{p.lift === null ? "–" : pct(p.lift, 0)}</b>
        <span>{liftNote}</span>
      </div>
    </div>
  );
}
