import { Cpu } from 'lucide-react';
import { Fact, Meter, Notice, PageTitle, Panel } from '../components/common/ui.tsx';
import { bytes, dateAndTime, degrees, duration, percent } from '../lib/format.ts';
import type { PageProps } from './index.ts';

const HEAT = { normal: 'Normal', warm: 'Warm', hot: 'Hot: the processor slows down' };

export function SystemPage({ snapshot }: PageProps) {
  if (!snapshot) return <Notice>Waiting for the first values …</Notice>;
  const { cpu, memory, temperature, power } = snapshot;
  return (
    <div className="space-y-6">
      <PageTitle icon={Cpu} title="System" about="The machine, its processor, memory and temperature" />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Fact label="Machine" note={snapshot.architecture}>{snapshot.model ?? 'Unknown model'}</Fact>
        <Fact label="Operating system" note={`Kernel ${snapshot.kernel}`}>{snapshot.os}</Fact>
        <Fact label="Name">{snapshot.name}</Fact>
        <Fact label="Running for" note={`since ${dateAndTime(snapshot.time - snapshot.uptime_seconds)}`}>{duration(snapshot.uptime_seconds)}</Fact>
      </div>

      <Panel title="Processor" about={`${cpu.cores.length} cores${cpu.frequency_mhz ? `, now at ${cpu.frequency_mhz} MHz` : ''}`}>
        <div className="grid gap-x-8 gap-y-4 sm:grid-cols-2">
          {cpu.cores.map((load, i) => (
            <div key={i}>
              <div className="mb-1.5 flex justify-between text-sm"><span className="text-slate-400">Core {i + 1}</span><span className="font-medium tabular-nums">{percent(load)}</span></div>
              <Meter value={load} label={`Core ${i + 1}`} />
            </div>
          ))}
        </div>
        {cpu.load && (
          <div className="mt-6 border-t border-brand-border pt-5">
            <div className="grid grid-cols-3 gap-4">
              {(['1 minute', '5 minutes', '15 minutes'] as const).map((span, i) => (
                <div key={span}><div className="text-sm text-slate-400">Load, {span}</div><div className="mt-1 text-xl font-semibold">{cpu.load![i]!.toFixed(2)}</div></div>
              ))}
            </div>
            <p className="mt-3 text-sm text-slate-400">The load says how many programs want to run at once. Up to {cpu.cores.length} nobody has to wait.</p>
          </div>
        )}
      </Panel>

      <div className="grid gap-6 lg:grid-cols-2">
        <Panel title="Memory" about={`${bytes(memory.used)} of ${bytes(memory.total)} in use`}>
          <Meter value={memory.percent} label="Memory in use" />
          <dl className="mt-5 space-y-2 text-sm">
            <div className="flex justify-between gap-6"><dt className="text-slate-400">Available for programs</dt><dd className="whitespace-nowrap">{bytes(memory.available)}</dd></div>
            <div className="flex justify-between gap-6"><dt className="text-slate-400">Files kept in memory, given back when needed</dt><dd className="whitespace-nowrap">{bytes(memory.cached)}</dd></div>
            <div className="flex justify-between gap-6"><dt className="text-slate-400">Swap in use</dt><dd className="whitespace-nowrap">{memory.swap_total ? `${bytes(memory.swap_used)} of ${bytes(memory.swap_total)}` : 'No swap'}</dd></div>
          </dl>
        </Panel>

        <Panel title="Temperature and power" about={temperature ? `Sensor ${temperature.sensor}` : undefined}>
          <div className="text-3xl font-semibold">{degrees(temperature?.celsius)}</div>
          <p className="mt-1 text-sm text-slate-400">{temperature ? HEAT[temperature.status] : 'This machine has no temperature sensor that can be read.'}</p>
          <dl className="mt-5 space-y-2 text-sm">
            <div className="flex justify-between gap-6"><dt className="text-slate-400">Fan</dt><dd>{snapshot.fan_rpm === null ? 'No fan that reports its speed' : snapshot.fan_rpm ? `${snapshot.fan_rpm} rpm` : 'Off'}</dd></div>
            <div className="flex justify-between gap-6"><dt className="text-slate-400">Power supply and speed now</dt><dd className="text-right">{power ? power.now.join(', ') || 'Fine' : 'Only a Raspberry Pi tells'}</dd></div>
            {power && <div className="flex justify-between gap-6"><dt className="text-slate-400">Since the last start</dt><dd className="text-right">{power.since_start.join(', ') || 'No problem'}</dd></div>}
          </dl>
        </Panel>
      </div>
    </div>
  );
}
