import { Box, Play, RotateCw, ScrollText, Square, X } from 'lucide-react';
import { useState } from 'react';
import { KeyGate } from '../components/common/KeyGate.tsx';
import { Badge, Button, Empty, Notice, PageTitle, Panel } from '../components/common/ui.tsx';
import { api } from '../lib/api.ts';
import { bytes, NONE } from '../lib/format.ts';
import { explain, useLoad } from '../lib/hooks.ts';
import { useKey } from '../lib/key.tsx';
import type { Container } from '../lib/types.ts';

type Action = 'start' | 'stop' | 'restart';
const TONES: Record<string, 'good' | 'warn' | 'plain'> = { running: 'good', restarting: 'warn', paused: 'warn', dead: 'warn' };

function Logs({ container, onClose }: { container: Container; onClose: () => void }) {
  const { data, error, busy, reload } = useLoad(() => api.containerLogs(container.id), [container.id]);
  return (
    <Panel title={`Log of ${container.name}`} about="The last 200 lines" flush
      side={<span className="flex gap-2"><Button icon={RotateCw} spin={busy} onClick={reload}>Refresh</Button><Button icon={X} onClick={onClose}>Close</Button></span>}>
      {error ? <div className="p-5"><Notice kind="bad">{error}</Notice></div>
        : <pre className="max-h-96 overflow-auto bg-brand-darkest p-5 font-mono text-xs leading-relaxed wrap-break-word whitespace-pre-wrap" tabIndex={0}>{data === null ? 'Loading …' : data || 'This container has not written anything.'}</pre>}
    </Panel>
  );
}

export function ContainersPage() {
  const { open } = useKey();
  const { data, error, reload } = useLoad(api.containers, [], 5);
  const [sure, setSure] = useState<{ container: Container; action: Action } | null>(null);
  const [logs, setLogs] = useState<Container | null>(null);
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<{ kind: 'good' | 'bad'; text: string } | null>(null);

  const withKey = (action: () => void) => (open ? action() : setAsking(true));
  const act = async (container: Container, action: Action) => {
    setSure(null);
    setBusy(true);
    setResult(null);
    let outcome: typeof result;
    try {
      outcome = { kind: 'good', text: `${(await api.containerAction(container.id, action)).message}.` };
    } catch (problem) {
      outcome = { kind: 'bad', text: explain(problem) };
    }
    await reload();
    setResult(outcome);
    setBusy(false);
  };

  const containers = data?.containers ?? [], running = containers.filter((container) => container.state === 'running');
  const uncounted = running.length > 0 && running.every((container) => container.memory_used === null);
  return (
    <div className="space-y-6">
      <PageTitle icon={Box} title="Containers" about={data?.available ? `${running.length} of ${containers.length} are running` : 'What runs in Docker'} />
      {asking && !open && <KeyGate what="This">{null}</KeyGate>}
      {error && <Notice kind="bad">{error}</Notice>}
      {data && !data.available && <Notice kind="warn">{data.problem}</Notice>}
      {result && <Notice kind={result.kind}>{result.text}</Notice>}
      {sure && (
        <Notice kind="warn">
          <p className="mb-3">{sure.action === 'stop' ? 'Stop' : 'Restart'} {sure.container.name}? Whoever is using it now is interrupted.</p>
          <span className="flex gap-2"><Button look="danger" onClick={() => act(sure.container, sure.action)}>{sure.action === 'stop' ? 'Stop' : 'Restart'}</Button><Button onClick={() => setSure(null)}>Cancel</Button></span>
        </Notice>
      )}
      {logs && open && <Logs key={logs.id} container={logs} onClose={() => setLogs(null)} />}

      {data?.available && (
        <div className="card overflow-hidden">
          <ul className="divide-y divide-brand-border">
            {containers.map((container) => {
              const up = container.state === 'running';
              return (
                <li key={container.id} className="grid grid-cols-[1fr_auto] items-center gap-x-4 gap-y-2 px-5 py-4 md:grid-cols-[minmax(0,3fr)_minmax(0,2fr)_minmax(0,2fr)_7rem]">
                  <div className="min-w-0"><h2 className="font-semibold wrap-break-word">{container.name}</h2><div className="text-xs wrap-break-word text-slate-400">{container.image}</div></div>
                  <div className="col-span-2 flex flex-wrap items-center gap-x-3 gap-y-1 md:col-span-1 md:block">
                    <Badge tone={TONES[container.state] ?? 'plain'}>{container.state}</Badge>
                    <div className="text-xs text-slate-400 md:mt-1">{container.status}</div>
                  </div>
                  <div className="col-span-2 text-sm text-slate-300 tabular-nums md:col-span-1">
                    {up && <div>Processor {container.cpu_percent === null ? NONE : `${container.cpu_percent.toFixed(1)} %`}{container.memory_used !== null && ` · ${bytes(container.memory_used)}`}</div>}
                    <div className="text-xs text-slate-400">{container.ports.length ? `Port ${container.ports.join(', ')}` : 'No ports'}</div>
                  </div>
                  <div className="col-start-2 row-start-1 flex justify-end gap-1 md:col-start-4">
                    {[
                      { name: 'Log of', icon: ScrollText, show: true, run: () => setLogs(container) },
                      { name: 'Restart', icon: RotateCw, show: up, run: () => setSure({ container, action: 'restart' }) },
                      { name: 'Stop', icon: Square, show: up, run: () => setSure({ container, action: 'stop' }) },
                      { name: 'Start', icon: Play, show: !up, run: () => void act(container, 'start') },
                    ].filter((one) => one.show).map(({ name, icon: Icon, run }) => (
                      <button key={name} type="button" disabled={busy} onClick={() => withKey(run)} aria-label={`${name} ${container.name}`} title={name.replace(' of', '')}
                        className="rounded-lg p-2 text-slate-300 hover:bg-slate-800 hover:text-cyan-300 disabled:opacity-50"><Icon className="size-4" /></button>
                    ))}
                  </div>
                </li>
              );
            })}
          </ul>
          {!containers.length && <Empty>Docker is running, but there are no containers.</Empty>}
        </div>
      )}
      {uncounted && (
        <Notice>
          This system does not count the memory of containers. On Raspberry Pi OS, add <code className="font-mono">cgroup_enable=memory</code> to the end of the line in <code className="font-mono">/boot/firmware/cmdline.txt</code> and restart.
        </Notice>
      )}
    </div>
  );
}
