import { useState } from "react";
import type { ToolCall } from "../types";

const NAMES: Record<string, string> = {
  list_products: "Listed products",
  get_product_report: "Read product report",
  get_weekly_series: "Read weekly series",
  compare_products: "Compared products",
  get_anomalies: "Listed unusual weeks",
  get_customer_segments: "Read customer segments",
};

export default function ToolTrace({ trace }: { trace: ToolCall[] }) {
  const [open, setOpen] = useState(false);
  if (!trace.length) return null;
  return (
    <div className="trace">
      <button className="disclose" aria-expanded={open} onClick={() => setOpen(!open)}>
        Data looked up <span className="count">{trace.length}</span>
      </button>
      {open && (
        <ol>
          {trace.map((t, i) => (
            <li key={i}>
              <b>{NAMES[t.tool] ?? t.tool}</b>
              {Object.keys(t.input).length > 0 && <code>{Object.values(t.input).map(String).join(", ")}</code>}
              <details>
                <summary>Result</summary>
                <pre>{JSON.stringify(t.result, null, 2)}</pre>
              </details>
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}
