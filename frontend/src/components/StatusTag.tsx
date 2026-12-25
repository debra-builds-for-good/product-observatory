import type { Status } from "../types";

const ICON: Record<Status["kind"], string> = {
  anomaly: "▲",
  promo_works: "✓",
  promo_negative: "▼",
  promo_inconclusive: "○",
};

/** Status always carries an icon and a word, never colour alone. */
export default function StatusTag({ status }: { status: Status | null }) {
  if (!status) return null;
  return (
    <span className={`status status-${status.kind}`}>
      <span aria-hidden="true">{ICON[status.kind]} </span>
      {status.label}
    </span>
  );
}
