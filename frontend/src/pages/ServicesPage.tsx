import { ExternalLink, Layers, Pencil, Plus, Radar, RefreshCw, Trash2 } from 'lucide-react';
import { type FormEvent, useState } from 'react';
import { KeyGate } from '../components/common/KeyGate.tsx';
import { Button, Empty, Notice, PageTitle, ServiceState } from '../components/common/ui.tsx';
import { api } from '../lib/api.ts';
import { ago, linkOf } from '../lib/format.ts';
import { explain, useLoad } from '../lib/hooks.ts';
import { useKey } from '../lib/key.tsx';
import type { Service, ServiceEntry } from '../lib/types.ts';

const BLANK: ServiceEntry = { id: '', name: '', description: '', category: 'Other', check: 'http', host: '127.0.0.1', port: 80, path: '/', link: 'auto' };

const entryOf = ({ id, name, description, category, check, host, port, path, link }: ServiceEntry): ServiceEntry => ({ id, name, description, category, check, host, port, path, link });

/** "Uptime Kuma" → "uptime-kuma", with a number behind it if that is taken. */
function idFor(name: string, taken: string[]): string {
  const base = name.normalize('NFKD').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 36) || 'service';
  let id = base;
  for (let n = 2; taken.includes(id); n++) id = `${base}-${n}`;
  return id;
}

function Editor({ start, onSave, onCancel }: { start: ServiceEntry; onSave: (entry: ServiceEntry) => Promise<void>; onCancel: () => void }) {
  const [entry, setEntry] = useState(start);
  const [ownLink, setOwnLink] = useState(!['auto', 'none'].includes(start.link));
  const [problem, setProblem] = useState<string | null>(null);
  const change = (values: Partial<ServiceEntry>) => setEntry({ ...entry, ...values });

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    try {
      await onSave(entry);
    } catch (error) {
      setProblem(explain(error));
    }
  };
  const label = 'grid gap-1.5 text-sm text-slate-300';
  return (
    <form onSubmit={submit} className="card space-y-4 p-5">
      <h2 className="font-semibold">{start.id ? `Change ${start.name}` : 'Add a service'}</h2>
      <div className="grid gap-4 sm:grid-cols-2">
        <label className={label}>Name<input required maxLength={60} value={entry.name} onChange={(e) => change({ name: e.target.value })} className="field" /></label>
        <label className={label}>Group<input required maxLength={40} value={entry.category} onChange={(e) => change({ category: e.target.value })} className="field" /></label>
        <label className={`${label} sm:col-span-2`}>What it does<input maxLength={160} value={entry.description} onChange={(e) => change({ description: e.target.value })} className="field" /></label>
        <label className={label}>How to check it
          <select value={entry.check} onChange={(e) => change({ check: e.target.value as ServiceEntry['check'], ...(e.target.value === 'tcp' && entry.link === 'auto' && { link: 'none' }) })} className="field">
            <option value="http">Web page (http)</option><option value="https">Web page (https)</option><option value="tcp">Open port (tcp)</option>
          </select>
        </label>
        <div className="grid grid-cols-[1fr_7rem] gap-3">
          <label className={label}>Computer<input required value={entry.host} onChange={(e) => change({ host: e.target.value.trim() })} className="field min-w-0" /></label>
          <label className={label}>Port<input required type="number" min={1} max={65535} value={entry.port || ''} onChange={(e) => change({ port: Number(e.target.value) })} className="field min-w-0" /></label>
        </div>
        {entry.check !== 'tcp' && <label className={label}>Page to ask for<input required value={entry.path} onChange={(e) => change({ path: e.target.value.trim() })} className="field" /></label>}
        <label className={label}>Link on this dashboard
          <select value={ownLink ? 'own' : entry.link} className="field" onChange={(e) => {
            setOwnLink(e.target.value === 'own');
            change({ link: e.target.value === 'own' ? 'https://' : e.target.value });
          }}>
            <option value="auto">Same computer and port</option><option value="own">Another address</option><option value="none">No link</option>
          </select>
        </label>
        {ownLink && <label className={label}>Address<input required type="url" pattern="https?://.+" value={entry.link} onChange={(e) => change({ link: e.target.value.trim() })} className="field" /></label>}
      </div>
      {problem && <Notice kind="bad">{problem}</Notice>}
      <div className="flex gap-2"><Button type="submit" look="main">Save</Button><Button onClick={onCancel}>Cancel</Button></div>
    </form>
  );
}

export function ServicesPage() {
  const { open } = useKey();
  const { data, error, setData } = useLoad(api.services, [], 15);
  const [editing, setEditing] = useState<ServiceEntry | null>(null);
  const [removing, setRemoving] = useState<string | null>(null);
  const [found, setFound] = useState<ServiceEntry[] | null>(null);
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const services = data ?? [];

  const attempt = async (action: () => Promise<void>) => {
    setBusy(true);
    setProblem(null);
    try {
      await action();
    } catch (reason) {
      setProblem(explain(reason));
    } finally {
      setBusy(false);
    }
  };
  const store = async (entries: ServiceEntry[]) => setData(await api.saveServices(entries.map(entryOf)));
  const saveOne = async (entry: ServiceEntry) => {
    await store(entry.id ? services.map((one) => (one.id === entry.id ? entry : one)) : [...services, { ...entry, id: idFor(entry.name, services.map((one) => one.id)) }]);
    setEditing(null);
  };
  const withKey = (action: () => void) => (open ? action() : setAsking(true));

  const groups = [...new Set(services.map((service) => service.category))];
  return (
    <div className="space-y-6">
      <PageTitle icon={Layers} title="Services" about="Programs that this dashboard keeps an eye on">
        <Button icon={RefreshCw} spin={busy} disabled={busy} onClick={() => attempt(async () => setData(await api.checkServices()))}>Check now</Button>
        <Button icon={Radar} disabled={busy} onClick={() => withKey(() => attempt(async () => setFound(await api.findServices())))}>Find programs</Button>
        <Button icon={Plus} look="main" onClick={() => withKey(() => setEditing(BLANK))}>Add</Button>
      </PageTitle>

      {asking && !open && <KeyGate what="Changing the list">{null}</KeyGate>}
      {(problem ?? error) && <Notice kind="bad">{problem ?? error}</Notice>}
      {editing && open && <Editor key={editing.id || 'new'} start={editing} onSave={saveOne} onCancel={() => setEditing(null)} />}

      {found && (
        <div className="card space-y-3 p-5">
          <h2 className="font-semibold">{found.length ? 'Found on this device' : 'Nothing new was found on this device'}</h2>
          <p className="text-sm text-slate-400">Known programs are recognised by their answer. You can add everything else yourself.</p>
          {found.map((entry) => (
            <div key={entry.id} className="flex items-center justify-between gap-3 text-sm">
              <span><span className="font-semibold">{entry.name}</span> <span className="text-slate-400">on port {entry.port}</span></span>
              <Button icon={Plus} disabled={busy} onClick={() => attempt(async () => {
                await store([...services, entry]);
                setFound(found.filter((one) => one !== entry));
              })}>Add</Button>
            </div>
          ))}
          <Button onClick={() => setFound(null)}>Close</Button>
        </div>
      )}

      {data && !services.length && <div className="card"><Empty>The list is empty. "Find programs" looks for known ones on this device, "Add" takes any other.</Empty></div>}
      {groups.map((group) => (
        <section key={group}>
          <h2 className="mb-3 text-sm font-semibold text-slate-400">{group}</h2>
          <ul className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {services.filter((service) => service.category === group).map((service) => (
              <Card key={service.id} service={service} editable={open} removing={removing === service.id} busy={busy}
                onEdit={() => setEditing(entryOf(service))} onRemove={() => setRemoving(service.id)} onKeep={() => setRemoving(null)}
                onReallyRemove={() => attempt(() => store(services.filter((one) => one.id !== service.id)))} />
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}

function Card({ service, editable, removing, busy, onEdit, onRemove, onKeep, onReallyRemove }: {
  service: Service; editable: boolean; removing: boolean; busy: boolean; onEdit: () => void; onRemove: () => void; onKeep: () => void; onReallyRemove: () => void;
}) {
  const link = linkOf(service, location);
  return (
    <li className="card flex flex-col justify-between gap-4 p-5">
      <div>
        <div className="flex items-start justify-between gap-3">
          <h3 className="font-semibold">{service.name}</h3>
          <ServiceState status={service.status} />
        </div>
        <p className="mt-1 text-sm text-slate-400">{service.description}</p>
      </div>
      <div className="flex items-end justify-between gap-3 text-xs text-slate-400">
        <span>
          {service.host === '127.0.0.1' ? 'Port' : service.host} {service.port}
          {service.response_ms !== null && ` · ${service.response_ms} ms`}
          {service.checked && <><br />checked {ago(service.checked)}</>}
        </span>
        {removing ? (
          <span className="flex gap-2"><Button look="danger" disabled={busy} onClick={onReallyRemove}>Remove</Button><Button onClick={onKeep}>Keep</Button></span>
        ) : (
          <span className="flex gap-1">
            {editable && <button type="button" onClick={onEdit} aria-label={`Change ${service.name}`} className="rounded-lg p-2 text-slate-300 hover:bg-slate-800"><Pencil className="size-4" /></button>}
            {editable && <button type="button" onClick={onRemove} aria-label={`Remove ${service.name}`} className="rounded-lg p-2 text-slate-300 hover:bg-slate-800"><Trash2 className="size-4" /></button>}
            {link && <a href={link} target="_blank" rel="noopener noreferrer" aria-label={`Open ${service.name}`} className="rounded-lg p-2 text-cyan-300 hover:bg-slate-800"><ExternalLink className="size-4" /></a>}
          </span>
        )}
      </div>
    </li>
  );
}
