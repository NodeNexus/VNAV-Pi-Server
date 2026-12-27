import { Download, Search, ScrollText } from 'lucide-react';
import { useDeferredValue, useState } from 'react';
import { Events } from '../components/common/Events.tsx';
import { Button, Choice, Notice, PageTitle, Panel } from '../components/common/ui.tsx';
import { api } from '../lib/api.ts';
import { useLoad } from '../lib/hooks.ts';
import { save } from '../lib/save.ts';
import type { Severity } from '../lib/types.ts';

const SEVERITIES = [['', 'All'], ['INFO', 'Info'], ['WARN', 'Warnings'], ['ERROR', 'Errors']] as const;

export function LogsPage() {
  const [severity, setSeverity] = useState<Severity | ''>('');
  const [source, setSource] = useState('');
  const [text, setText] = useState('');
  const search = useDeferredValue(text.trim());
  const { data, error } = useLoad(() => api.events({ limit: 500, severity, source, search }), [severity, source, search], 10);
  const events = data?.events ?? [];

  const download = () => save(new Blob([events.map((event) => `${new Date(event.time * 1000).toISOString()} ${event.severity} ${event.source}: ${event.message}\n`).join('')]), 'events.txt');

  return (
    <div className="space-y-6">
      <PageTitle icon={ScrollText} title="Events" about="What this dashboard has noticed or done since it started">
        <Button icon={Download} onClick={download} disabled={!events.length}>Save as text</Button>
      </PageTitle>
      <div className="flex flex-wrap items-center gap-3">
        <Choice label="Kind" options={SEVERITIES} value={severity} onChange={setSeverity} />
        <select aria-label="Source" value={source} onChange={(event) => setSource(event.target.value)} className="field">
          <option value="">Every source</option>
          {data?.sources.map((name) => <option key={name}>{name}</option>)}
        </select>
        <label className="relative min-w-52 flex-1">
          <Search className="absolute top-2.5 left-3 size-4 text-slate-400" aria-hidden />
          <input type="search" value={text} onChange={(event) => setText(event.target.value)} aria-label="Search" placeholder="Search" className="field w-full pl-9" />
        </label>
      </div>
      {error && <Notice kind="bad">{error}</Notice>}
      <Panel title={`${events.length} ${events.length === 1 ? 'event' : 'events'}`} about="Logs of containers are on the page Containers, system messages on the page Commands." flush>
        <Events events={events} />
      </Panel>
    </div>
  );
}
