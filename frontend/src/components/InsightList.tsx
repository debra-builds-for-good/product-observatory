import type { Insight } from "../types";

const FLAG: Record<Insight["kind"], string> = { anomaly: "Anomaly", promotion: "Promotion", trend: "Trend", stable: "Stable" };

interface Props {
  insights: Insight[];
  showProduct?: boolean;
  onPick?: (productId: string) => void;
}

export default function InsightList({ insights, showProduct = false, onPick }: Props) {
  return (
    <ol className="insights">
      {insights.map((i, n) => (
        <li key={`${i.product_id}-${i.kind}-${n}`}>
          <span className={`flag tone-${i.tone}`}>{FLAG[i.kind]}</span>
          <span>
            {showProduct && (
              onPick
                ? <button className="link" onClick={() => onPick(i.product_id)}>{i.product_name}</button>
                : <b>{i.product_name}</b>
            )}
            {showProduct && ": "}
            {i.text}
          </span>
        </li>
      ))}
    </ol>
  );
}
