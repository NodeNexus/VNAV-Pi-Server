import { type KeyboardEvent, type PointerEvent, useEffect, useRef, useState } from 'react';
import { clock, NONE, timeTicks } from '../../lib/format.ts';
import type { Measure, Point } from '../../lib/types.ts';

export interface Line {
  id: Measure;
  name: string;
}

interface Props {
  title: string;
  lines: readonly Line[];
  points: Point[];
  from: number;
  to: number;
  step: number;
  marks: number[];
  text: (value: number | null) => string;
  axisText: (value: number) => string;
  limit?: { value: number; name: string };
  /** The time that is pointed at, in all charts at once. */
  at: number | null;
  onPoint: (time: number | null) => void;
}

const COLOURS = ['var(--color-series-1)', 'var(--color-series-2)'];
const HEIGHT = 190, LEFT = 64, RIGHT = 12, TOP = 10, BOTTOM = 24;

export function LineChart({ title, lines, points, from, to, step, marks, text, axisText, limit, at, onPoint }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  const [here, setHere] = useState(false);

  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setWidth(entry!.contentRect.width));
    observer.observe(box.current!);
    return () => observer.disconnect();
  }, []);

  const low = marks[0]!, high = marks.at(-1)!;
  const x = (time: number) => LEFT + ((time - from) / (to - from)) * (width - LEFT - RIGHT);
  const y = (value: number) => TOP + (1 - (Math.min(high, Math.max(low, value)) - low) / (high - low)) * (HEIGHT - TOP - BOTTOM);
  const shown = points.filter((point) => point.time >= from - step && point.time <= to);
  const pointed = at === null ? undefined : shown.find((point) => point.time === at);
  const last = shown.at(-1);

  const path = (line: Line) => {
    let d = '', before: Point | null = null;
    for (const point of shown) {
      const value = point[line.id];
      if (value !== null) d += `${before && point.time - before.time <= 2.5 * step ? 'L' : 'M'}${x(point.time).toFixed(1)},${y(value).toFixed(1)}`;
      before = value === null ? null : point;
    }
    return d;
  };

  const nearest = (event: PointerEvent) => {
    const time = from + ((event.clientX - box.current!.getBoundingClientRect().left - LEFT) / (width - LEFT - RIGHT)) * (to - from);
    let best: Point | null = null;
    for (const point of shown) if (!best || Math.abs(point.time - time) < Math.abs(best.time - time)) best = point;
    onPoint(best?.time ?? null);
    setHere(true);
  };
  const leave = () => {
    onPoint(null);
    setHere(false);
  };
  const keys = (event: KeyboardEvent) => {
    if (event.key === 'Escape') return leave();
    const now = pointed ? shown.indexOf(pointed) : shown.length - 1;
    const next = { ArrowLeft: now - 1, ArrowRight: now + 1, Home: 0, End: shown.length - 1 }[event.key];
    if (next === undefined || !shown.length) return;
    event.preventDefault();
    onPoint(shown[Math.min(shown.length - 1, Math.max(0, next))]!.time);
    setHere(true);
  };

  const summary = `${title}: ${lines.map((line) => `${lines.length > 1 ? `${line.name} ` : ''}${text(last?.[line.id] ?? null)}`).join(', ')}`;
  return (
    <section className="card p-5">
      <div className="mb-3">
        <h3 className="text-sm font-semibold">{title}</h3>
        <div className="mt-1 flex gap-4 text-sm">
          {lines.map((line, i) => (
            <span key={line.id} className="flex items-center gap-1.5 text-slate-400">
              {lines.length > 1 && <span className="h-0.5 w-3.5 rounded-full" style={{ background: COLOURS[i] }} aria-hidden />}
              {lines.length > 1 && line.name}
              <span className="font-semibold text-slate-100">{text(last?.[line.id] ?? null)}</span>
            </span>
          ))}
        </div>
      </div>
      <div ref={box} className="relative select-none rounded" style={{ height: HEIGHT }} role="img" aria-label={`${summary}. The table has all values.`} tabIndex={0}
        onPointerMove={nearest} onPointerDown={nearest} onPointerLeave={leave} onKeyDown={keys} onBlur={leave}>
        {width > 0 && (
          <svg width={width} height={HEIGHT} className="block" aria-hidden>
            {marks.map((mark) => (
              <g key={mark}>
                <line x1={LEFT} x2={width - RIGHT} y1={y(mark)} y2={y(mark)} stroke="var(--color-brand-border)" />
                <text x={LEFT - 8} y={y(mark) + 4} textAnchor="end" className="fill-slate-400 text-[11px] tabular-nums">{axisText(mark)}</text>
              </g>
            ))}
            {timeTicks(from, to).map((time) => {
              const place = x(time);
              return place > LEFT + 14 && place < width - RIGHT - 14 && (
                <text key={time} x={place} y={HEIGHT - 6} textAnchor="middle" className="fill-slate-400 text-[11px] tabular-nums">{clock(time)}</text>
              );
            })}
            {limit && limit.value <= high && (
              <g>
                <line x1={LEFT} x2={width - RIGHT} y1={y(limit.value)} y2={y(limit.value)} stroke="#94a3b8" strokeWidth="1.5" strokeDasharray="6 4" />
                <text x={width - RIGHT} y={y(limit.value) - 5} textAnchor="end" className="fill-slate-300 text-[11px]">{limit.name}</text>
              </g>
            )}
            {lines.map((line, i) => {
              const d = path(line);
              return d && <path key={line.id} d={d} fill="none" stroke={COLOURS[i]} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />;
            })}
            {pointed && <line x1={x(pointed.time)} x2={x(pointed.time)} y1={TOP} y2={HEIGHT - BOTTOM} stroke="#94a3b8" />}
            {(pointed ?? last) && lines.map((line, i) => {
              const point = pointed ?? last!, value = point[line.id];
              return value !== null && <circle key={line.id} cx={x(point.time)} cy={y(value)} r="4" fill={COLOURS[i]} stroke="var(--color-brand-card)" strokeWidth="2" />;
            })}
          </svg>
        )}
        {here && pointed && (
          <div className="pointer-events-none absolute top-1 z-10 min-w-36 rounded-lg border border-brand-border bg-brand-darkest/95 px-3 py-2 text-xs shadow-card"
            style={x(pointed.time) > width / 2 ? { right: width - x(pointed.time) + 12 } : { left: x(pointed.time) + 12 }}>
            <div className="mb-1 text-slate-400">{clock(pointed.time, step < 60)}</div>
            {lines.map((line, i) => (
              <div key={line.id} className="flex items-center gap-2 py-0.5">
                <span className="h-0.5 w-3 rounded-full" style={{ background: COLOURS[i] }} />
                <span className="font-semibold text-slate-100">{pointed[line.id] === null ? NONE : text(pointed[line.id])}</span>
                <span className="text-slate-400">{line.name}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}
