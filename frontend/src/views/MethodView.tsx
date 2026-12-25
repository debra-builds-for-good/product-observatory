import { api } from "../api";
import { useAsync } from "../hooks";
import type { BenchmarkScore, MethodScore } from "../types";

const pc = (x: number | null) => (x === null ? "–" : `${(x * 100).toFixed(0)}%`);

function Row({ name, s }: { name: string; s: MethodScore }) {
  return (
    <tr>
      <th scope="row">{name}</th>
      <td className="num">{s.detected} of {s.planted_events}</td>
      <td className="num">{s.false_alarms.length}</td>
      <td className="num">{s.false_alarms_per_100_weeks?.toFixed(1) ?? "–"}</td>
      <td className="num">{s.promo_verdicts_correct} of {s.promo_verdicts_total}</td>
    </tr>
  );
}

function BenchRow({ name, s }: { name: string; s: BenchmarkScore }) {
  return (
    <tr>
      <th scope="row">{name}</th>
      <td className="num">{pc(s.recall)}</td>
      <td className="num">{s.false_alarms_per_100_weeks.toFixed(2)}</td>
      <td className="num">{pc(s.promo_verdict_accuracy)}</td>
    </tr>
  );
}

export default function MethodView() {
  const { data: e, error } = useAsync(() => api.evaluation(), "evaluation");
  if (error) return <p className="error" role="alert">{error}</p>;
  if (!e) return <p className="muted">Scoring the methods…</p>;
  const { prototype, current } = e.anomaly_and_promotion;
  const b = e.benchmark;
  const cut = b ? 1 - b.anomaly_and_promotion.current.false_alarms_per_100_weeks / b.anomaly_and_promotion.prototype.false_alarms_per_100_weeks : null;
  const archetypes = Object.keys(Object.values(e.segmentation.crosstab)[0] ?? {});
  return (
    <>
      <section className="lede">
        <p>
          <b>The data is synthetic, so the right answers are known.</b> The generator plants stock-outs and viral spikes,
          sets how well each promotion should work, and assigns each customer a hidden shopper type. This page scores the
          statistics and the clustering against that ground truth.
        </p>
        {cut !== null && b && (
          <p className="meta">Over {b.seeds.length} generated datasets, the current method cuts false alarms by {(cut * 100).toFixed(0)}% against the prototype's, with recall {pc(b.anomaly_and_promotion.current.recall)} against {pc(b.anomaly_and_promotion.prototype.recall)}.</p>
        )}
      </section>

      <div className="stats">
        {b && <div className="stat"><b>{b.anomaly_and_promotion.current.false_alarms_per_100_weeks.toFixed(1)}</b><span>false alarms per 100 normal weeks (prototype: {b.anomaly_and_promotion.prototype.false_alarms_per_100_weeks.toFixed(1)})</span></div>}
        {b && <div className="stat"><b>{pc(b.anomaly_and_promotion.current.recall)}</b><span>of planted stock-outs and spikes found, {b.seeds.length} datasets</span></div>}
        <div className="stat"><b>{e.segmentation.adjusted_rand_index.toFixed(2)}</b><span>adjusted Rand index, segments vs hidden shopper types (1 = perfect, 0 = chance)</span></div>
      </div>

      <section className="panel" aria-labelledby="h-live">
        <h2 id="h-live" className="cap">This dataset <span>planted events and promotions</span></h2>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Method</th><th className="num">Planted events found</th><th className="num">False alarms</th><th className="num">Per 100 normal weeks</th><th className="num">Promotion verdicts right</th></tr></thead>
            <tbody><Row name="Prototype (as specified)" s={prototype} /><Row name="Current" s={current} /></tbody>
          </table>
        </div>
        {current.missed.length > 0 && <p className="note">Missed by the current method: {current.missed.map((m) => `${m.product}, w/c ${m.week}`).join("; ")}.</p>}
        {current.false_alarms.length > 0 && <p className="note">False alarms: {current.false_alarms.map((m) => `${m.product}, w/c ${m.week}`).join("; ")}.</p>}
      </section>

      {b && (
        <section className="panel" aria-labelledby="h-bench">
          <h2 id="h-bench" className="cap">Benchmark <span>{b.seeds.length} freshly generated datasets · {b.anomaly_and_promotion.current.normal_weeks_tested.toLocaleString("en-GB")} normal weeks</span></h2>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Method</th><th className="num">Recall</th><th className="num">False alarms per 100 weeks</th><th className="num">Promotion verdicts right</th></tr></thead>
              <tbody><BenchRow name="Prototype (as specified)" s={b.anomaly_and_promotion.prototype} /><BenchRow name="Current" s={b.anomaly_and_promotion.current} /></tbody>
            </table>
          </div>
          <p className="note">
            Segmentation across the same datasets: mean adjusted Rand index {b.segmentation.mean_adjusted_rand_index.toFixed(2)} (lowest {b.segmentation.min_adjusted_rand_index.toFixed(2)}).
            The silhouette score chose {Object.entries(b.segmentation.k_chosen).map(([k, n]) => `${k} segments ${n} times`).join(", ")}; the generator uses {b.segmentation.true_shopper_types} shopper types.
            Promotion seekers are the hardest to separate: like occasional shoppers they visit rarely, and they differ mainly in when they buy.
          </p>
        </section>
      )}

      <section className="panel" aria-labelledby="h-what">
        <h2 id="h-what" className="cap">What changed from the prototype <span>and why</span></h2>
        <ol className="changes">
          <li><b>Level shifts.</b> Flagged weeks are left out of later baselines, so a lasting change (such as a seasonal upswing) kept being flagged week after week. A run of three or more flagged weeks on the same side is now treated as a new level and goes back into the baseline. Short events stay anomalies.</li>
          <li><b>Steadier noise estimate.</b> The baseline is still fitted to the last 8 normal weeks, but the spread is measured over 13. A median of 8 residuals is unsteady and often too small.</li>
          <li><b>Small-sample correction.</b> Residuals from a straight line fitted to n points run small, so the spread is scaled by √(n ÷ (n − 2)).</li>
          <li><b>Promotions that backfire.</b> An interval entirely below 0% is now reported as a backfire, not as "inconclusive".</li>
        </ol>
      </section>

      <section className="panel" aria-labelledby="h-xtab">
        <h2 id="h-xtab" className="cap">Segments vs hidden shopper types <span>customers in each pair</span></h2>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Segment found</th>{archetypes.map((a) => <th key={a} className="num">{a.replace(/_/g, " ")}</th>)}</tr></thead>
            <tbody>
              {Object.entries(e.segmentation.crosstab).map(([seg, row]) => (
                <tr key={seg}><th scope="row">{seg}</th>{archetypes.map((a) => <td key={a} className="num">{(row[a] ?? 0).toLocaleString("en-GB")}</td>)}</tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
