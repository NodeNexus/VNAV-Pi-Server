import { Clock, Globe, Shield, Wifi } from 'lucide-react';
import dusk from '../../assets/mountain-dusk.jpg';
import { duration } from '../../lib/format.ts';
import type { Snapshot } from '../../lib/types.ts';
import { Badge } from '../common/ui.tsx';

export function HeroBanner({ snapshot }: { snapshot: Snapshot | null }) {
  const network = snapshot?.network;
  return (
    <header className="relative overflow-hidden rounded-2xl border border-brand-border bg-brand-panel bg-cover bg-center" style={{ backgroundImage: `url(${dusk})` }}>
      <div className="flex min-h-56 flex-col justify-between gap-8 bg-linear-to-r from-brand-darkest via-brand-darkest/80 to-brand-darkest/20 p-6 md:p-8">
        <div className="flex flex-wrap gap-2">
          {snapshot && <Badge tone="cyan" icon={Clock}>Running for {duration(snapshot.uptime_seconds)}</Badge>}
          {network?.local_ip && <Badge icon={Globe}>{network.local_ip}</Badge>}
          {network?.tailscale_ip && <Badge tone="good" icon={Wifi}>Tailscale {network.tailscale_ip}</Badge>}
          {network?.cloudflare_tunnel && <Badge tone="good" icon={Shield}>Cloudflare Tunnel</Badge>}
        </div>
        <div>
          <h1 className="text-4xl font-extrabold tracking-tight wrap-break-word md:text-5xl">{snapshot?.name ?? 'vnavhomelab'}</h1>
          <p className="mt-2 text-slate-200">{snapshot ? [snapshot.model, snapshot.os].filter(Boolean).join(' · ') : 'Waiting for the first values …'}</p>
        </div>
      </div>
    </header>
  );
}
