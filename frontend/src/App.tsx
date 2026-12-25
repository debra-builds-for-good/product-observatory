import { useEffect, useState } from "react";
import { api } from "./api";
import { useAsync } from "./hooks";
import AskView from "./views/AskView";
import CustomersView from "./views/CustomersView";
import MethodView from "./views/MethodView";
import ProductsView from "./views/ProductsView";
import type { Health } from "./types";

const TABS = [
  { id: "products", label: "Products" },
  { id: "customers", label: "Customers" },
  { id: "ask", label: "Ask the data" },
  { id: "method", label: "Method" },
] as const;
type Tab = (typeof TABS)[number]["id"];

const fromHash = (): Tab => {
  const h = window.location.hash.slice(1);
  return (TABS.find((t) => t.id === h)?.id ?? "products") as Tab;
};

export default function App() {
  const [tab, setTab] = useState<Tab>(fromHash);
  const [health, setHealth] = useState<Health | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const overview = useAsync(() => api.overview(), "overview");

  useEffect(() => {
    const onHash = () => setTab(fromHash());
    window.addEventListener("hashchange", onHash);
    api.health().then(setHealth).catch((e: Error) => setHealthError(e.message));
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  useEffect(() => {
    document.title = `${TABS.find((t) => t.id === tab)?.label} · Product Observatory`;
  }, [tab]);

  const dbProblem = health && health.database !== "ready"
    ? "The database isn't set up yet. Run: python -m observatory.db init (npm start does this for you)."
    : null;

  return (
    <div className="wrap">
      <a className="skip" href="#main">Skip to content</a>
      <header className="site">
        <div className="wordmark">
          Product Observatory
          <span>Weekly product analytics · synthetic loyalty data</span>
        </div>
        <nav aria-label="Sections">
          {TABS.map((t) => (
            <a key={t.id} href={`#${t.id}`} aria-current={tab === t.id ? "page" : undefined}>{t.label}</a>
          ))}
        </nav>
      </header>

      {(healthError || dbProblem) && <p className="error banner" role="alert">{healthError ?? dbProblem}</p>}

      <main id="main">
        {tab === "products" && (overview.data
          ? <ProductsView overview={overview.data} />
          : overview.error ? <p className="error" role="alert">{overview.error}</p> : <p className="muted">Loading products…</p>)}
        {tab === "customers" && <CustomersView />}
        {tab === "ask" && <AskView health={health} />}
        {tab === "method" && <MethodView />}
      </main>

      <footer className="site">
        <span>All products, customers and figures are synthetic. No real retailer or customer data is used.</span>
        <span>{health ? `${health.database_backend} · ${health.llm_available ? "Claude on" : "Claude off"}` : ""}</span>
      </footer>
    </div>
  );
}
