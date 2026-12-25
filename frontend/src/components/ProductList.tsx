import Sparkline from "./Sparkline";
import StatusTag from "./StatusTag";
import { pct } from "../format";
import type { ProductSummary } from "../types";

interface Props {
  products: ProductSummary[];
  selected: string;
  onSelect: (id: string) => void;
}

export default function ProductList({ products, selected, onSelect }: Props) {
  return (
    <ul className="plist" aria-label="Products">
      {products.map((p) => {
        const on = p.id === selected;
        return (
          <li key={p.id}>
            <button className={`p-item ${on ? "is-on" : ""}`} aria-pressed={on} onClick={() => onSelect(p.id)}>
              <span className="p-name">{p.name}</span>
              <span className="p-cat">
                {p.category}
                <StatusTag status={p.status} />
              </span>
              <Sparkline values={p.sparkline} />
              <span className="p-chg">
                {p.trend13 === null ? "–" : `${p.trend13 >= 0 ? "↑" : "↓"} ${pct(p.trend13)}`}
                <span className="sr-only"> over the last 13 weeks</span>
              </span>
            </button>
          </li>
        );
      })}
    </ul>
  );
}
