import { Lock, LockOpen, Menu } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import type { LiveState } from '../../lib/api.ts';
import { useKey } from '../../lib/key.tsx';
import { KeyForm } from '../common/KeyGate.tsx';
import { Button } from '../common/ui.tsx';

const STATES = { connecting: ['bg-slate-500', 'Connecting'], live: ['bg-emerald-400', 'Live'], offline: ['bg-rose-500', 'No connection'] } as const;

export function Header({ title, state, onMenu }: { title: string; state: LiveState; onMenu: () => void }) {
  const { open, lock } = useKey();
  const dialog = useRef<HTMLDialogElement>(null);
  const [asked, setAsked] = useState(0); // a fresh form every time
  const [dot, text] = STATES[state];

  useEffect(() => {
    if (open) dialog.current?.close();
  }, [open]);

  return (
    <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-brand-border bg-brand-darkest/90 px-4 backdrop-blur lg:px-8">
      <div className="flex items-center gap-2">
        <button type="button" onClick={onMenu} aria-label="Open the menu" className="rounded-lg p-2 text-slate-300 hover:bg-slate-800 lg:hidden"><Menu className="size-5" /></button>
        <span className="text-sm font-semibold">{title}</span>
      </div>
      <div className="flex items-center gap-3">
        <span role="status" className="flex items-center gap-2 text-sm text-slate-300"><span className={`size-2 rounded-full ${dot}`} aria-hidden />{text}</span>
        {open
          ? <Button icon={LockOpen} onClick={lock} title="Forget the admin key in this tab">Lock</Button>
          : <Button icon={Lock} onClick={() => { setAsked(asked + 1); dialog.current?.showModal(); }}>Unlock</Button>}
      </div>
      <dialog ref={dialog} aria-label="Enter the admin key" className="card m-auto w-[min(28rem,calc(100vw-2rem))] p-6 text-slate-100 backdrop:bg-black/70">
        <h2 className="mb-1 font-semibold">Enter the admin key</h2>
        <p className="mb-4 text-sm text-slate-400">It opens files, commands, container logs and everything that changes something.</p>
        <KeyForm key={asked} />
        <form method="dialog" className="mt-3 text-right"><Button type="submit">Cancel</Button></form>
      </dialog>
    </header>
  );
}
