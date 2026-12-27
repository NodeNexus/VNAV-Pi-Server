import { ago, dateAndTime } from '../../lib/format.ts';
import type { LogEvent } from '../../lib/types.ts';
import { Badge, Empty } from './ui.tsx';

const TONES = { INFO: 'plain', WARN: 'warn', ERROR: 'bad' } as const;
const WORDS = { INFO: 'Info', WARN: 'Warning', ERROR: 'Error' };

export function Events({ events }: { events: LogEvent[] }) {
  if (!events.length) return <Empty>Nothing to show.</Empty>;
  return (
    <ul className="divide-y divide-brand-border">
      {events.map((event) => (
        <li key={event.id} className="grid grid-cols-[4.5rem_1fr] items-baseline gap-x-3 gap-y-1 px-5 py-3 text-sm sm:grid-cols-[4.5rem_1fr_auto]">
          <span><Badge tone={TONES[event.severity]}>{WORDS[event.severity]}</Badge></span>
          <span className="min-w-0 wrap-break-word">{event.message}</span>
          <span className="col-start-2 text-xs text-slate-400 sm:col-start-3">
            {event.source} · <time dateTime={new Date(event.time * 1000).toISOString()} title={dateAndTime(event.time, true)}>{ago(event.time)}</time>
          </span>
        </li>
      ))}
    </ul>
  );
}
