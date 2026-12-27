import { CircleAlert, CircleCheck, Info, type LucideIcon, TriangleAlert } from 'lucide-react';
import type { ButtonHTMLAttributes, ReactNode } from 'react';

export function PageTitle({ icon: Icon, title, about, children }: { icon: LucideIcon; title: string; about: string; children?: ReactNode }) {
  return (
    <div className="card flex flex-col justify-between gap-4 p-5 md:flex-row md:items-center">
      <div className="flex items-center gap-3">
        <div className="flex size-10 shrink-0 items-center justify-center rounded-xl border border-cyan-500/30 bg-cyan-500/10 text-cyan-400">
          <Icon className="size-5" aria-hidden />
        </div>
        <div>
          <h1 className="text-xl font-bold">{title}</h1>
          <p className="text-sm text-slate-400">{about}</p>
        </div>
      </div>
      {children && <div className="flex flex-wrap items-center gap-2">{children}</div>}
    </div>
  );
}

export function Panel({ title, about, children, side, flush = false }: { title: string; about?: string; children: ReactNode; side?: ReactNode; flush?: boolean }) {
  return (
    <section className="card overflow-hidden">
      <div className={`flex flex-wrap items-center justify-between gap-3 p-5 ${flush ? 'border-b border-brand-border' : 'pb-0'}`}>
        <div>
          <h2 className="font-semibold">{title}</h2>
          {about && <p className="text-sm text-slate-400">{about}</p>}
        </div>
        {side}
      </div>
      <div className={flush ? '' : 'p-5'}>{children}</div>
    </section>
  );
}

const TONES = {
  plain: 'border-slate-600 bg-slate-800/60 text-slate-300',
  cyan: 'border-cyan-500/40 bg-cyan-500/10 text-cyan-300',
  good: 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300',
  warn: 'border-amber-500/40 bg-amber-500/10 text-amber-300',
  bad: 'border-rose-500/40 bg-rose-500/10 text-rose-300',
};
export type Tone = keyof typeof TONES;

export function Badge({ tone = 'plain', icon: Icon, children }: { tone?: Tone; icon?: LucideIcon; children: ReactNode }) {
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium whitespace-nowrap ${TONES[tone]}`}>
      {Icon && <Icon className="size-3.5" aria-hidden />}
      {children}
    </span>
  );
}

const NOTICES = { info: ['cyan', Info], good: ['good', CircleCheck], warn: ['warn', TriangleAlert], bad: ['bad', CircleAlert] } as const;

export function Notice({ kind = 'info', children }: { kind?: keyof typeof NOTICES; children: ReactNode }) {
  const [tone, Icon] = NOTICES[kind];
  return (
    <div role={kind === 'bad' ? 'alert' : 'status'} className={`flex items-start gap-2.5 rounded-xl border p-3.5 text-sm ${TONES[tone]}`}>
      <Icon className="mt-0.5 size-4 shrink-0" aria-hidden />
      <div className="min-w-0 wrap-break-word">{children}</div>
    </div>
  );
}

const DOTS: Record<string, string> = { running: 'bg-emerald-400', unhealthy: 'bg-amber-400', stopped: 'bg-rose-500' };
const WORDS: Record<string, string> = { running: 'Running', unhealthy: 'Error', stopped: 'Not answering', unknown: 'Not checked yet' };

export function ServiceState({ status }: { status: string }) {
  return (
    <span className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-300">
      <span className={`size-2 rounded-full ${DOTS[status] ?? 'bg-slate-500'}`} aria-hidden />
      {WORDS[status] ?? status}
    </span>
  );
}

const BUTTONS = {
  main: 'border-cyan-500/50 bg-cyan-500/15 text-cyan-200 hover:bg-cyan-500/25',
  plain: 'border-brand-border bg-brand-base text-slate-300 hover:border-slate-500 hover:text-slate-100',
  danger: 'border-rose-500/50 bg-rose-500/15 text-rose-200 hover:bg-rose-500/25',
};

export function Button({ look = 'plain', icon: Icon, spin = false, children, className = '', ...rest }: { look?: keyof typeof BUTTONS; icon?: LucideIcon; spin?: boolean } & ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button type="button" {...rest} className={`inline-flex min-h-9 items-center justify-center gap-1.5 rounded-lg border px-3 text-sm font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${BUTTONS[look]} ${className}`}>
      {Icon && <Icon className={`size-4 ${spin ? 'animate-spin' : ''}`} aria-hidden />}
      {children}
    </button>
  );
}

/** Two or more choices of which one is active. */
export function Choice<T extends string>({ label, options, value, onChange }: { label: string; options: readonly (readonly [T, string])[]; value: T; onChange: (value: T) => void }) {
  return (
    <div role="group" aria-label={label} className="inline-flex rounded-lg border border-brand-border bg-brand-base p-0.5">
      {options.map(([id, text]) => (
        <button key={id} type="button" aria-pressed={value === id} onClick={() => onChange(id)}
          className={`min-h-8 rounded-md px-3 text-sm font-medium transition-colors ${value === id ? 'bg-cyan-500/20 text-cyan-200' : 'text-slate-400 hover:text-slate-200'}`}>
          {text}
        </button>
      ))}
    </div>
  );
}

/** The bar turns amber and red when little is left. */
export function Meter({ value, label, warn = 80, bad = 92 }: { value: number; label: string; warn?: number; bad?: number }) {
  const [fill, track] = value >= bad ? ['bg-rose-500', 'bg-rose-500/20'] : value >= warn ? ['bg-amber-400', 'bg-amber-400/20'] : ['bg-series-1', 'bg-series-1/20'];
  return (
    <div role="meter" aria-label={label} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(value)} className={`h-2 w-full overflow-hidden rounded-full ${track}`}>
      <div className={`h-full rounded-full transition-[width] duration-500 ${fill}`} style={{ width: `${Math.min(100, Math.max(0, value))}%` }} />
    </div>
  );
}

export function Fact({ label, children, note }: { label: string; children: ReactNode; note?: ReactNode }) {
  return (
    <div className="rounded-xl border border-brand-border bg-brand-base p-4">
      <div className="text-sm text-slate-400">{label}</div>
      <div className="mt-1 text-lg font-semibold wrap-break-word">{children}</div>
      {note && <div className="mt-1 text-xs text-slate-400">{note}</div>}
    </div>
  );
}

export const Empty = ({ children }: { children: ReactNode }) => <div className="px-5 py-10 text-center text-sm text-slate-400">{children}</div>;
