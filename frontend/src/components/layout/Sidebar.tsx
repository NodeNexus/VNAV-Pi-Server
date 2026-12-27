import { X } from 'lucide-react';
import { bytes, percent } from '../../lib/format.ts';
import type { Snapshot } from '../../lib/types.ts';
import { type Page, PAGES } from '../../pages/index.ts';
import { Meter } from '../common/ui.tsx';

export function Sidebar({ page, snapshot, open, onClose }: { page: Page; snapshot: Snapshot | null; open: boolean; onClose: () => void }) {
  const numbers: Record<string, string | undefined> = {
    services: snapshot?.services.total ? `${snapshot.services.running}/${snapshot.services.total}` : undefined,
    containers: snapshot?.containers ? `${snapshot.containers.running}/${snapshot.containers.total}` : undefined,
  };
  return (
    <>
      {open && <div className="fixed inset-0 z-40 bg-black/70 lg:hidden" onClick={onClose} />}
      <aside className={`fixed inset-y-0 left-0 z-50 flex w-64 flex-col border-r border-brand-border bg-brand-base transition-[translate,visibility] duration-200 lg:visible lg:translate-x-0 ${open ? 'visible translate-x-0' : 'invisible -translate-x-full'}`}>
        <div className="flex items-center gap-3 border-b border-brand-border p-5">
          <img src="./rpi-logo.svg" alt="" className="size-9" />
          <div className="min-w-0 flex-1">
            <div className="font-bold">vnavhomelab</div>
            <div className="truncate text-sm text-slate-400">{snapshot?.name ?? '…'}</div>
          </div>
          <button type="button" onClick={onClose} aria-label="Close the menu" className="rounded-lg p-2 text-slate-300 hover:bg-slate-800 lg:hidden"><X className="size-5" /></button>
        </div>

        <nav aria-label="Pages" className="flex-1 space-y-1 overflow-y-auto p-3">
          {PAGES.map(({ id, title, icon: Icon }) => (
            <a key={id} href={`#/${id}`} aria-current={page.id === id ? 'page' : undefined}
              className={`flex min-h-10 items-center gap-3 rounded-lg border px-3 text-sm font-medium transition-colors ${page.id === id ? 'border-cyan-500/40 bg-cyan-500/10 text-cyan-200' : 'border-transparent text-slate-300 hover:bg-slate-800/60'}`}>
              <Icon className="size-4" aria-hidden />
              <span className="flex-1">{title}</span>
              {numbers[id] && <span className="text-xs text-slate-400 tabular-nums">{numbers[id]}</span>}
            </a>
          ))}
        </nav>

        {snapshot && (
          <div className="space-y-2 border-t border-brand-border p-4 text-sm">
            <div className="font-medium">{snapshot.model ?? snapshot.os}</div>
            <div className="flex justify-between text-slate-400"><span>Memory</span><span>{bytes(snapshot.memory.used)} of {bytes(snapshot.memory.total)}</span></div>
            <Meter value={snapshot.memory.percent} label={`Memory in use: ${percent(snapshot.memory.percent)}`} />
          </div>
        )}
      </aside>
    </>
  );
}
