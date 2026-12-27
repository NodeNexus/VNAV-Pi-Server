import { Settings } from 'lucide-react';
import { useEffect, useState } from 'react';
import { KeyForm } from '../components/common/KeyGate.tsx';
import { Button, Notice, PageTitle, Panel } from '../components/common/ui.tsx';
import { api } from '../lib/api.ts';
import { explain, useLoad } from '../lib/hooks.ts';
import { useKey } from '../lib/key.tsx';

export function SettingsPage() {
  const { open, lock } = useKey();
  const { data, error, setData } = useLoad(api.settings, []);
  const [seconds, setSeconds] = useState<number | null>(null);
  const [result, setResult] = useState<{ kind: 'good' | 'bad'; text: string } | null>(null);

  useEffect(() => {
    if (data) setSeconds((now) => now ?? data.sampling_interval);
  }, [data]);

  const save = async () => {
    try {
      const saved = await api.saveSettings(seconds!);
      setData(saved);
      setResult({ kind: 'good', text: `Saved. The dashboard measures every ${saved.sampling_interval} seconds now.` });
    } catch (problem) {
      setResult({ kind: 'bad', text: explain(problem) });
    }
  };

  return (
    <div className="space-y-6">
      <PageTitle icon={Settings} title="Settings" about={data ? `vnavhomelab ${data.version}` : 'vnavhomelab'} />
      {error && <Notice kind="bad">{error}</Notice>}
      {result && <Notice kind={result.kind}>{result.text}</Notice>}

      <Panel title="How often to measure" about="More often shows more detail and costs a little more processor time.">
        {data && seconds !== null && (
          <div className="space-y-4">
            <label className="block text-sm">
              <span className="mb-2 block">Every <span className="font-semibold">{seconds}</span> {seconds === 1 ? 'second' : 'seconds'}</span>
              <input type="range" min={data.shortest} max={data.longest} step={1} value={seconds} onChange={(event) => setSeconds(Number(event.target.value))} disabled={!open} className="w-full max-w-md accent-cyan-400" />
            </label>
            <Button look="main" onClick={save} disabled={!open || seconds === data.sampling_interval}>Save</Button>
            {!open && <p className="text-sm text-slate-400">Enter the admin key below to change this.</p>}
          </div>
        )}
      </Panel>

      <Panel title="Admin key" about="It opens files, commands, container logs and everything that changes something.">
        {data && !data.key_set ? (
          <Notice kind="warn">The server has no admin key, so all of this is locked for everybody. Set <code className="font-mono">ADMIN_API_KEY</code> in the settings file and restart the dashboard.</Notice>
        ) : open ? (
          <div className="flex flex-wrap items-center gap-4 text-sm"><span>This tab is unlocked until you close it.</span><Button onClick={lock}>Lock it now</Button></div>
        ) : <div className="max-w-md"><KeyForm /></div>}
      </Panel>
    </div>
  );
}
