import { ArrowDown, ArrowUp, Network } from 'lucide-react';
import { Badge, Fact, Notice, PageTitle, Panel } from '../components/common/ui.tsx';
import { bytes, NONE, prefix, rate } from '../lib/format.ts';
import type { PageProps } from './index.ts';

const Both = ({ down, up }: { down: string; up: string }) => (
  <>
    <div className="flex items-center gap-1.5"><ArrowDown className="size-3.5 text-slate-400" aria-label="received" />{down}</div>
    <div className="flex items-center gap-1.5"><ArrowUp className="size-3.5 text-slate-400" aria-label="sent" />{up}</div>
  </>
);

export function NetworkPage({ snapshot }: PageProps) {
  if (!snapshot) return <Notice>Waiting for the first values …</Notice>;
  const { network } = snapshot;
  const cards = [...network.interfaces].sort((a, b) => Number(b.physical) - Number(a.physical) || Number(b.up) - Number(a.up) || a.name.localeCompare(b.name));
  return (
    <div className="space-y-6">
      <PageTitle icon={Network} title="Network" about="Addresses, traffic and the ways in from outside" />
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Fact label="Local address" note={network.gateway ? `Router ${network.gateway}` : undefined}>{network.local_ip ?? NONE}</Fact>
        <Fact label="Traffic now" note={`${rate(network.upload)} up`}>{rate(network.download)} down</Fact>
        <Fact label="Tailscale">{network.tailscale_ip ?? 'Not connected'}</Fact>
        <Fact label="Cloudflare Tunnel" note={network.cloudflare_tunnel ? 'cloudflared is running' : undefined}>{network.cloudflare_tunnel ? 'Running' : 'Not running'}</Fact>
      </div>
      <Panel title="Network cards" about="Traffic is counted since the last start" flush>
        <div className="overflow-x-auto">
          <table className="w-full tabular-nums">
            <thead className="bg-brand-base"><tr>{['Name', 'State', 'Address', 'MAC', 'Speed', 'Now', 'In total'].map((title) => <th key={title} className="th">{title}</th>)}</tr></thead>
            <tbody className="divide-y divide-brand-border">
              {cards.map((card) => (
                <tr key={card.name}>
                  <td className="td font-semibold text-slate-100">{card.name}{!card.physical && <span className="ml-2 text-xs font-normal text-slate-400">virtual</span>}</td>
                  <td className="td"><Badge tone={card.up ? 'good' : 'plain'}>{card.up ? 'Up' : 'Down'}</Badge></td>
                  <td className="td whitespace-nowrap">{card.ip ? `${card.ip}${card.netmask ? `/${prefix(card.netmask)}` : ''}` : NONE}</td>
                  <td className="td whitespace-nowrap">{card.mac ?? NONE}</td>
                  <td className="td whitespace-nowrap">{card.speed_mbps ? `${card.speed_mbps} Mbit/s` : NONE}</td>
                  <td className="td whitespace-nowrap"><Both down={rate(card.download)} up={rate(card.upload)} /></td>
                  <td className="td whitespace-nowrap"><Both down={bytes(card.received)} up={bytes(card.sent)} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  );
}
