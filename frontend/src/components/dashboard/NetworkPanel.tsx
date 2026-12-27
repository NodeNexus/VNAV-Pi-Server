import { ArrowDown, ArrowUp } from 'lucide-react';
import { NONE, rate } from '../../lib/format.ts';
import type { Snapshot } from '../../lib/types.ts';
import { Panel } from '../common/ui.tsx';

export function NetworkPanel({ network }: { network: Snapshot['network'] | undefined }) {
  const rows = [
    ['Local address', network?.local_ip ?? NONE],
    ['Router', network?.gateway ?? NONE],
    ['Tailscale', network ? network.tailscale_ip ?? 'Not connected' : NONE],
    ['Cloudflare Tunnel', network ? (network.cloudflare_tunnel ? 'Running' : 'Not running') : NONE],
  ];
  return (
    <Panel title="Network" side={<a href="#/network" className="text-sm font-medium text-cyan-300 hover:text-cyan-200">Details</a>}>
      <div className="mb-4 grid grid-cols-2 gap-3">
        <div className="rounded-xl border border-brand-border bg-brand-base p-3.5">
          <div className="flex items-center gap-1.5 text-sm text-slate-400"><ArrowDown className="size-4" aria-hidden />Download</div>
          <div className="mt-1 text-xl font-semibold">{rate(network?.download)}</div>
        </div>
        <div className="rounded-xl border border-brand-border bg-brand-base p-3.5">
          <div className="flex items-center gap-1.5 text-sm text-slate-400"><ArrowUp className="size-4" aria-hidden />Upload</div>
          <div className="mt-1 text-xl font-semibold">{rate(network?.upload)}</div>
        </div>
      </div>
      <dl className="space-y-2 text-sm">
        {rows.map(([name, value]) => <div key={name} className="flex justify-between gap-4"><dt className="text-slate-400">{name}</dt><dd>{value}</dd></div>)}
      </dl>
    </Panel>
  );
}
