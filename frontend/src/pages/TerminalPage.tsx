import { Play, SquareTerminal } from 'lucide-react';
import { useState } from 'react';
import { KeyGate } from '../components/common/KeyGate.tsx';
import { Notice, PageTitle, Panel } from '../components/common/ui.tsx';
import { api } from '../lib/api.ts';
import { explain, useLoad } from '../lib/hooks.ts';
import type { Command, CommandResult } from '../lib/types.ts';

export function TerminalPage() {
  const { data, error } = useLoad(api.commands, []);
  const [result, setResult] = useState<CommandResult | null>(null);
  const [running, setRunning] = useState<string | null>(null);
  const [problem, setProblem] = useState<string | null>(null);

  const run = async (command: Command) => {
    setRunning(command.id);
    setProblem(null);
    try {
      setResult(await api.run(command.id));
    } catch (reason) {
      setProblem(explain(reason));
    } finally {
      setRunning(null);
    }
  };

  const commands = data?.filter((command) => command.installed) ?? [], missing = data?.filter((command) => !command.installed) ?? [];
  return (
    <div className="space-y-6">
      <PageTitle icon={SquareTerminal} title="Commands" about="Fixed commands that only look. Nothing else can be run from here." />
      <KeyGate what="Running commands">
        {(error ?? problem) && <Notice kind="bad">{error ?? problem}</Notice>}
        <div className="grid gap-6 lg:grid-cols-[18rem_1fr]">
          <div className="card h-fit space-y-5 p-4">
            {[...new Set(commands.map((command) => command.group))].map((group) => (
              <div key={group}>
                <h2 className="mb-1 px-2 text-xs font-semibold text-slate-400">{group}</h2>
                {commands.filter((command) => command.group === group).map((command) => (
                  <button key={command.id} type="button" onClick={() => run(command)} disabled={running !== null} title={command.line}
                    className="flex min-h-9 w-full items-center gap-2 rounded-lg px-2 text-left text-sm hover:bg-slate-800 disabled:opacity-50">
                    <Play className={`size-3.5 text-cyan-400 ${running === command.id ? 'animate-pulse' : ''}`} aria-hidden />{command.label}
                  </button>
                ))}
              </div>
            ))}
            {missing.length > 0 && <p className="px-2 text-xs text-slate-400">Not on this machine: {[...new Set(missing.map((command) => command.line.split(' ')[0]))].join(', ')}</p>}
          </div>
          <div aria-live="polite" className="min-w-0">
            {result ? (
              <Panel title={result.line} about={result.exit_code ? `Ended with error ${result.exit_code} after ${result.seconds} s` : `Took ${result.seconds} s`} flush>
                <pre className="max-h-[36rem] overflow-auto bg-brand-darkest p-5 font-mono text-xs leading-relaxed" tabIndex={0}>
                  {result.output || (!result.errors && 'No output.')}
                  {result.errors && <span className="text-rose-300">{result.output && '\n'}{result.errors}</span>}
                </pre>
              </Panel>
            ) : <Notice>Choose a command. Its answer appears here.</Notice>}
          </div>
        </div>
      </KeyGate>
    </div>
  );
}
