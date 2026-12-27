/** The last minutes at a glance. The numbers beside it say what it means, so it needs no axis. */
export function Sparkline({ values, floor = 0, ceiling }: { values: (number | null)[]; floor?: number; ceiling?: number }) {
  const known = values.filter((value): value is number => value !== null);
  if (known.length < 2) return <div className="h-8" />;
  const top = Math.max(ceiling ?? 0, ...known, floor + 1e-9);
  const spots = values.map((value, i) => (value === null ? null : [(i / (values.length - 1)) * 100, 30 - ((value - floor) / (top - floor)) * 26] as const));
  let line = '', pen = false;
  for (const spot of spots) {
    if (spot) line += `${pen ? 'L' : 'M'}${spot[0].toFixed(1)},${spot[1].toFixed(1)}`;
    pen = spot !== null;
  }
  return (
    <svg viewBox="0 0 100 32" preserveAspectRatio="none" className="h-8 w-full" aria-hidden>
      <path d={line} fill="none" stroke="#64748b" strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" vectorEffect="non-scaling-stroke" />
    </svg>
  );
}
