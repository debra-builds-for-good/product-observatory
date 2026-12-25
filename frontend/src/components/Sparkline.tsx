interface Props {
  values: number[];
  width?: number;
  height?: number;
}

/** Tiny trend line; decorative, so hidden from screen readers (the change % beside it carries the meaning). */
export default function Sparkline({ values, width = 84, height = 26 }: Props) {
  if (values.length < 2) return null;
  const mn = Math.min(...values);
  const mx = Math.max(...values);
  const span = mx - mn || 1;
  const x = (i: number) => (i / (values.length - 1)) * width;
  const y = (v: number) => height - 2 - ((v - mn) / span) * (height - 4);
  const pts = values.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(" ");
  const last = values[values.length - 1] ?? 0;
  return (
    <svg className="spark" viewBox={`0 0 ${width} ${height}`} width={width} height={height} aria-hidden="true">
      <polyline points={pts} fill="none" stroke="var(--ink)" strokeWidth={1.5} strokeLinejoin="round" />
      <circle cx={width} cy={y(last)} r={2.5} fill="var(--ink)" />
    </svg>
  );
}
