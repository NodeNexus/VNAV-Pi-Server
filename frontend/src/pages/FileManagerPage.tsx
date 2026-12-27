import { ChevronRight, Download, File, Folder, FolderOpen, Lock, X } from 'lucide-react';
import { useState } from 'react';
import { KeyGate } from '../components/common/KeyGate.tsx';
import { Button, Empty, Notice, PageTitle, Panel } from '../components/common/ui.tsx';
import { api } from '../lib/api.ts';
import { bytes, dateAndTime, NONE } from '../lib/format.ts';
import { explain, useLoad } from '../lib/hooks.ts';
import { save } from '../lib/save.ts';
import type { Preview } from '../lib/types.ts';

const ICONS = { folder: Folder, file: File, locked: Lock };

function Browser() {
  const [path, setPath] = useState('');
  const [preview, setPreview] = useState<Preview | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const { data, error, busy } = useLoad(() => api.folder(path), [path]);

  const go = (to: string) => {
    setPath(to);
    setPreview(null);
    setProblem(null);
  };
  const attempt = async (action: () => Promise<void>) => {
    setProblem(null);
    try {
      await action();
    } catch (reason) {
      setProblem(explain(reason));
    }
  };
  const download = (file: string, name: string) => attempt(async () => save(await api.download(file), name));

  const parts = path ? path.split('/') : [];
  return (
    <>
      <nav aria-label="Folder" className="flex flex-wrap items-center gap-1 text-sm">
        <button type="button" onClick={() => go('')} className="rounded px-1.5 py-1 font-semibold text-cyan-300 hover:bg-slate-800">{data?.root ?? 'Folder'}</button>
        {parts.map((part, i) => (
          <span key={i} className="flex items-center gap-1">
            <ChevronRight className="size-4 text-slate-500" aria-hidden />
            <button type="button" onClick={() => go(parts.slice(0, i + 1).join('/'))} className="rounded px-1.5 py-1 hover:bg-slate-800">{part}</button>
          </span>
        ))}
      </nav>
      {(problem ?? error) && <Notice kind="bad">{problem ?? error}</Notice>}

      {preview && (
        <Panel title={preview.name} about={`${bytes(preview.size)}${preview.cut ? ', only the beginning is shown' : ''}`} flush
          side={<span className="flex gap-2"><Button icon={Download} onClick={() => download(preview.path, preview.name)}>Download</Button><Button icon={X} onClick={() => setPreview(null)}>Close</Button></span>}>
          {preview.text === null ? <Empty>This is not a text file.</Empty>
            : <pre className="max-h-[32rem] overflow-auto bg-brand-darkest p-5 font-mono text-xs leading-relaxed" tabIndex={0}>{preview.text || 'The file is empty.'}</pre>}
        </Panel>
      )}

      {data && (
        <div className={`card overflow-x-auto transition-opacity ${busy ? 'opacity-60' : ''}`}>
          <table className="w-full">
            <thead className="bg-brand-base"><tr>{['Name', 'Size', 'Changed'].map((title) => <th key={title} className="th">{title}</th>)}<th className="th" aria-label="Download" /></tr></thead>
            <tbody className="divide-y divide-brand-border">
              {data.items.map((item) => {
                const Icon = ICONS[item.kind], place = item.path;
                return (
                  <tr key={item.name}>
                    <td className="td">
                      {place === null ? <span className="flex items-center gap-2.5 text-slate-400" title="Leads outside of this folder, or cannot be read"><Icon className="size-4" aria-hidden />{item.name}</span> : (
                        <button type="button" onClick={() => (item.kind === 'folder' ? go(place) : attempt(async () => setPreview(await api.preview(place))))} className="flex items-center gap-2.5 text-left font-medium break-all text-slate-100 hover:text-cyan-300">
                          <Icon className={`size-4 shrink-0 ${item.kind === 'folder' ? 'text-cyan-400' : 'text-slate-400'}`} aria-hidden />{item.name}
                        </button>
                      )}
                    </td>
                    <td className="td whitespace-nowrap tabular-nums">{bytes(item.size)}</td>
                    <td className="td whitespace-nowrap">{item.changed === null ? NONE : dateAndTime(item.changed)}</td>
                    <td className="td text-right">{item.kind === 'file' && place !== null && <button type="button" onClick={() => download(place, item.name)} aria-label={`Download ${item.name}`} className="rounded-lg p-2 text-slate-300 hover:bg-slate-800"><Download className="size-4" /></button>}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          {!data.items.length && <Empty>This folder is empty.</Empty>}
          {data.more > 0 && <Empty>{data.more} more are not shown.</Empty>}
        </div>
      )}
    </>
  );
}

export function FileManagerPage() {
  const { data } = useLoad(api.settings, []);
  return (
    <div className="space-y-6">
      <PageTitle icon={FolderOpen} title="Files" about="One folder that you chose, to look at and to download from" />
      {data && !data.files_shared
        ? <Notice>No folder is shared. Write one into the settings file, as <code className="font-mono">ALLOWED_ROOT_PATH=/srv/shared</code>, and restart the dashboard.</Notice>
        : <KeyGate what="Looking at files"><Browser /></KeyGate>}
    </div>
  );
}
