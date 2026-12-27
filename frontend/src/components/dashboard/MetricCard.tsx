import type { LucideIcon } from 'lucide-react';
import type { ReactNode } from 'react';
import { Sparkline } from '../common/Sparkline.tsx';

interface Props {
  title: string;
  icon: LucideIcon;
  value: string;
  note: ReactNode;
  trend?: { values: (number | null)[]; floor?: number; ceiling?: number };
  children?: ReactNode;
}

export function MetricCard({ title, icon: Icon, value, note, trend, children }: Props) {
  return (
    <section className="card flex flex-col justify-between gap-3 p-4 sm:p-5">
      <div>
        <div className="flex items-center justify-between">
          <h2 className="text-sm text-slate-400">{title}</h2>
          <Icon className="size-5 text-cyan-400" aria-hidden />
        </div>
        <div className="mt-2 text-2xl font-semibold tracking-tight whitespace-nowrap sm:text-3xl">{value}</div>
        <div className="mt-1 min-h-6 text-sm text-slate-400">{note}</div>
      </div>
      {trend && <Sparkline {...trend} />}
      {children}
    </section>
  );
}
