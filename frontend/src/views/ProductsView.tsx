import { useState } from "react";
import { api } from "../api";
import { useAsync } from "../hooks";
import { longDate } from "../format";
import InsightList from "../components/InsightList";
import Kpis from "../components/Kpis";
import ProductList from "../components/ProductList";
import SalesChart from "../components/SalesChart";
import UpliftChart from "../components/UpliftChart";
import type { Overview } from "../types";

export default function ProductsView({ overview }: { overview: Overview }) {
  // open on the product behind the most important insight
  const [selected, setSelected] = useState(overview.insights[0]?.product_id ?? overview.products[0]?.id ?? "");
  const [window, setWindow] = useState(26);
  const [showPromos, setShowPromos] = useState(true);
  const [showTable, setShowTable] = useState(false);
  const report = useAsync(() => api.product(selected), selected);
  const p = report.data;
  const series = p ? p.series.slice(-window) : [];
  const anomalies = overview.insights.filter((i) => i.kind === "anomaly");

  const pick = (id: string) => {
    setSelected(id);
    document.getElementById("detail")?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  return (
    <>
      <section className="lede" aria-label="Summary">
        <p>
          <b>{overview.products.length} products</b> over 26 weeks to w/c {longDate(overview.last_week)}.{" "}
          {anomalies.length > 0
            ? <><b className="crit">{anomalies.length} unusual {anomalies.length === 1 ? "event needs" : "events need"} a look</b>, most important first below.</>
            : "Nothing unusual this period."}
        </p>
        <p className="meta">{overview.customers_active_last13.toLocaleString("en-GB")} active loyalty customers · {overview.baskets_last13.toLocaleString("en-GB")} baskets in the last 13 weeks · synthetic data</p>
      </section>

      <section className="panel" aria-labelledby="h-attention">
        <h2 id="h-attention" className="cap">What needs attention <span>ranked across all products</span></h2>
        <InsightList insights={overview.insights.filter((i) => i.priority >= 2).slice(0, 6)} showProduct onPick={pick} />
      </section>

      <div className="bar" role="toolbar" aria-label="Chart options">
        <div className="seg" role="group" aria-label="Time window">
          {[13, 26].map((w) => (
            <button key={w} aria-pressed={window === w} onClick={() => setWindow(w)}>{w} weeks</button>
          ))}
        </div>
        <div className="controls">
          <button className="tbtn" aria-pressed={showPromos} onClick={() => setShowPromos(!showPromos)}>Show promotions</button>
          <button className="tbtn" aria-pressed={showTable} onClick={() => setShowTable(!showTable)}>Table view</button>
        </div>
      </div>

      <div className="dash" id="detail">
        <aside>
          <h2 className="cap">Products <span>13-wk change</span></h2>
          <ProductList products={overview.products} selected={selected} onSelect={setSelected} />
        </aside>
        <div className={`detail ${report.loading && p ? "is-reloading" : ""}`} aria-busy={report.loading}>
          {report.error && <p className="error" role="alert">{report.error}</p>}
          {p && (
            <>
              <Kpis p={p} window={window} />
              <div className="chart-box">
                <div className="chart-title">
                  <h3>{p.name}: weekly units</h3>
                  <div className="legend" aria-hidden={showTable}>
                    <span><i className="lg-line" />Units sold</span>
                    <span><i className="lg-band" />Expected range</span>
                    {showPromos && <span><i className="lg-promo" />Promotion week</span>}
                    <span><i className="lg-anom" />Anomaly</span>
                  </div>
                </div>
                <SalesChart series={series} title={`${p.name} weekly units`} showPromos={showPromos} showTable={showTable} />
              </div>
              <div className="split">
                <section aria-labelledby="h-ins">
                  <h3 id="h-ins" className="cap">Insights <span>most important first</span></h3>
                  <InsightList insights={p.insights} />
                </section>
                <section aria-labelledby="h-up">
                  <h3 id="h-up" className="cap">Promotion uplift, all products <span>bar = 95% interval</span></h3>
                  <UpliftChart products={overview.products} selected={selected} onSelect={setSelected} />
                  <p className="note">Filled dot: the whole interval is on one side of 0%. Open dot: it crosses 0%, so the result is inconclusive.</p>
                </section>
              </div>
            </>
          )}
          {!p && !report.error && <p className="muted">Loading…</p>}
        </div>
      </div>
    </>
  );
}
