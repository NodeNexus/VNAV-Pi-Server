import { KeyRound, Lock } from 'lucide-react';
import { type FormEvent, type ReactNode, useState } from 'react';
import { explain } from '../../lib/hooks.ts';
import { useKey } from '../../lib/key.tsx';
import { Button, Notice } from './ui.tsx';

export function KeyForm({ onDone }: { onDone?: () => void }) {
  const { unlock } = useKey();
  const [text, setText] = useState('');
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setProblem(null);
    try {
      await unlock(text.trim());
      onDone?.();
    } catch (error) {
      setProblem(explain(error));
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="space-y-3">
      <div className="flex flex-wrap gap-2">
        <input type="password" autoComplete="current-password" value={text} onChange={(event) => setText(event.target.value)}
          aria-label="Admin key" placeholder="Admin key" className="field min-w-0 flex-1" />
        <Button type="submit" look="main" icon={KeyRound} disabled={busy || !text.trim()}>Unlock</Button>
      </div>
      {problem && <Notice kind="bad">{problem}</Notice>}
    </form>
  );
}

/** Shows its content once the admin key is there. */
export function KeyGate({ what, children }: { what: string; children: ReactNode }) {
  const { open } = useKey();
  if (open) return children;
  return (
    <div className="card mx-auto max-w-lg space-y-4 p-6">
      <div className="flex items-center gap-3">
        <Lock className="size-5 text-cyan-400" aria-hidden />
        <h2 className="font-semibold">{what} needs the admin key</h2>
      </div>
      <p className="text-sm text-slate-400">
        The installer showed the key at the end. On the Pi you can read it again with <code className="font-mono text-slate-200">sudo cat /etc/vnav-pi-server.env</code>. This tab forgets it when you close it.
      </p>
      <KeyForm />
    </div>
  );
}
