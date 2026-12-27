import { ChartLine, Table } from 'lucide-react';
import { useState } from 'react';
import { api } from '../../lib/api.ts';
import { clock, degrees, percent, rate, ticks } from '../../lib/format.ts';
import { useLoad } from '../../lib/hooks.ts';
import type { Measure, Point, Range } from '../../lib/types.ts';
import { LineChart } from '../common/LineChart.tsx';
import { Button, Choice, Notice } from '../common/ui.tsx';

const RANGES = [['15m', '15 minutes'], ['1h', '1 hour'], ['24h', '24 hours']] as const;
const EVERY = { '15m': 5, '1h': 15, '24h': 60 };

const COLUMNS: [Measure, string, (value: number | null) => string][] = [
  ['cpu', 'Processor', percent], ['memory', 'Memory', percent], ['temperature', 'Temperature', degrees],
  ['download', 'Download', rate], ['upload', 'Upload', rate], ['disk_read', 'Disk read', rate], ['disk_write', 'Disk write', rate],
];

const perSecond = (value: number) => rate(value).replace('.0 ', ' ');
const highest = (points: Point[], ...names: Measure[]) => Math.max(0, ...points.flatMap((point) => names.map((name) => point[name] ?? 0)));

export function History({ pi }: { pi: boolean }) {
  const [range, setRange] = useState<Range>('15m');
  const [table, setTable] = useState(false);
  const [at, setAt] = useState<number | null>(null);
  const { data, error } = useLoad(() => api.history(range), [range], EVERY[range]);

  const old = data?.range !== range;
  const points = data?.points ?? [];
  const to = points.at(-1)?.time ?? Date.now() / 1000, from = to - (data?.length_seconds ?? 900);
  const common = { points, from, to, step: data?.step_seconds ?? 5, at, onPoint: setAt };
  const network = ticks(Math.max(1024, highest(points, 'download', 'upload')), 4, 1024);
  const disk = ticks(Math.max(1024, highest(points, 'disk_read', 'disk_write')), 4, 1024);
  const measured = points.some((point) => point.temperature !== null);

  return (
    <section aria-label="History" className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-semibold">History</h2>
        <div className="flex flex-wrap items-center gap-2">
          <Choice label="Time range" options={RANGES} value={range} onChange={setRange} />
          <Button icon={table ? ChartLine : Table} onClick={() => setTable(!table)}>{table ? 'Charts' : 'Table'}</Button>
        </div>
      </div>
      {error && <Notice kind="bad">{error}</Notice>}
      {points.length > 0 && points.length < 3 && <Notice>The history starts when the dashboard starts. The lines appear in a moment.</Notice>}

      <div className={`transition-opacity ${old && data ? 'opacity-50' : ''}`}>
        {table ? (
          <div className="card max-h-[32rem] overflow-auto">
            <table className="w-full tabular-nums">
              <thead className="sticky top-0 bg-brand-base">
                <tr><th className="th">Time</th>{COLUMNS.map(([name, title]) => <th key={name} className="th">{title}</th>)}</tr>
              </thead>
              <tbody className="divide-y divide-brand-border">
                {points.toReversed().map((point) => (
                  <tr key={point.time}>
                    <td className="td whitespace-nowrap">{clock(point.time, common.step < 60)}</td>
                    {COLUMNS.map(([name, , text]) => <td key={name} className="td whitespace-nowrap">{text(point[name])}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="grid gap-4 lg:grid-cols-2">
            <LineChart {...common} title="Processor and memory" lines={[{ id: 'cpu', name: 'Processor' }, { id: 'memory', name: 'Memory' }]}
              marks={[0, 25, 50, 75, 100]} text={percent} axisText={(value) => `${value} %`} />
            <LineChart {...common} title={measured || !points.length ? 'Temperature' : 'Temperature (this machine does not tell)'} lines={[{ id: 'temperature', name: 'Temperature' }]}
              marks={[20, 40, 60, 80, 100]} text={degrees} axisText={(value) => `${value} °C`} limit={pi ? { value: 80, name: 'Slows down from 80 °C' } : undefined} />
            <LineChart {...common} title="Network" lines={[{ id: 'download', name: 'Download' }, { id: 'upload', name: 'Upload' }]}
              marks={network} text={rate} axisText={perSecond} />
            <LineChart {...common} title="Disk" lines={[{ id: 'disk_read', name: 'Read' }, { id: 'disk_write', name: 'Write' }]}
              marks={disk} text={rate} axisText={perSecond} />
          </div>
        )}
      </div>
    </section>
  );
}
