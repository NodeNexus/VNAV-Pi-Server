import { Cpu, HardDrive, MemoryStick, Thermometer } from 'lucide-react';
import { Events } from '../components/common/Events.tsx';
import { Badge, Meter, Notice, Panel } from '../components/common/ui.tsx';
import { HeroBanner } from '../components/dashboard/HeroBanner.tsx';
import { History } from '../components/dashboard/History.tsx';
import { MetricCard } from '../components/dashboard/MetricCard.tsx';
import { NetworkPanel } from '../components/dashboard/NetworkPanel.tsx';
import { ServicesGrid } from '../components/dashboard/ServicesGrid.tsx';
import { api } from '../lib/api.ts';
import { bytes, degrees, percent } from '../lib/format.ts';
import { useLoad } from '../lib/hooks.ts';
import type { PageProps } from './index.ts';

const HEAT = { normal: ['good', 'Normal'], warm: ['warn', 'Warm'], hot: ['bad', 'Hot'] } as const;

export function OverviewPage({ snapshot }: PageProps) {
  const past = useLoad(() => api.history('15m'), [], 5);
  const services = useLoad(api.services, [], 15);
  const events = useLoad(() => api.events({ limit: 6 }), [], 15);

  const trend = (name: 'cpu' | 'memory' | 'temperature') => (past.data?.points ?? []).map((point) => point[name]);
  const { cpu, memory, temperature, power } = snapshot ?? {};
  const disk = snapshot?.disks.find((one) => one.mount === '/') ?? snapshot?.disks[0];
  const heat = temperature && HEAT[temperature.status];

  return (
    <div className="space-y-6">
      <HeroBanner snapshot={snapshot} />
      {power?.now.map((problem) => <Notice key={problem} kind="warn">{problem}.</Notice>)}

      <div className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
        <MetricCard title="Processor" icon={Cpu} value={percent(cpu?.percent)} trend={{ values: trend('cpu'), ceiling: 100 }}
          note={cpu ? `${cpu.cores.length} cores${cpu.frequency_mhz ? ` at ${(cpu.frequency_mhz / 1000).toFixed(1)} GHz` : ''}` : ' '} />
        <MetricCard title="Memory" icon={MemoryStick} value={percent(memory?.percent)} trend={{ values: trend('memory'), ceiling: 100 }}
          note={memory ? `${bytes(memory.used)} of ${bytes(memory.total)}` : ' '} />
        <MetricCard title="Temperature" icon={Thermometer} value={degrees(temperature?.celsius)} trend={{ values: trend('temperature'), floor: 20, ceiling: 90 }}
          note={heat ? <Badge tone={heat[0]}>{heat[1]}</Badge> : snapshot ? 'This machine does not tell' : ' '} />
        <MetricCard title="Storage" icon={HardDrive} value={percent(disk?.percent)} note={disk ? `${bytes(disk.free)} free on ${disk.mount}` : ' '}>
          {disk && <div className="flex h-8 items-end pb-1"><Meter value={disk.percent} label={`Space in use on ${disk.mount}`} /></div>}
        </MetricCard>
      </div>

      <History pi={snapshot?.model?.includes('Raspberry Pi') ?? false} />

      <div className="grid gap-6 lg:grid-cols-2">
        <NetworkPanel network={snapshot?.network} />
        <ServicesGrid services={services.data} />
      </div>

      <Panel title="Latest events" flush side={<a href="#/logs" className="text-sm font-medium text-cyan-300 hover:text-cyan-200">All events</a>}>
        <Events events={events.data?.events ?? []} />
      </Panel>
    </div>
  );
}
