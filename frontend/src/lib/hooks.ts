import { type DependencyList, useCallback, useEffect, useRef, useState } from 'react';
import { type LiveState, openLive } from './api.ts';
import type { Snapshot } from './types.ts';

export const explain = (error: unknown) => (error instanceof Error ? error.message : 'Something went wrong.');

export function useLive() {
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [state, setState] = useState<LiveState>('connecting');
  useEffect(() => openLive(setSnapshot, setState), []);
  return { snapshot, state };
}

/** Loads now, when `deps` change, and every `seconds` while somebody is looking. Old data stays until new data is there. */
export function useLoad<T>(load: () => Promise<T>, deps: DependencyList, seconds = 0) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(true);
  const turn = useRef(0);

  // eslint-disable-next-line react-hooks/exhaustive-deps
  const action = useCallback(load, deps);
  const reload = useCallback(async () => {
    const mine = ++turn.current;
    setBusy(true);
    try {
      const found = await action();
      if (mine !== turn.current) return;
      setData(found);
      setError(null);
    } catch (problem) {
      if (mine === turn.current) setError(explain(problem));
    } finally {
      if (mine === turn.current) setBusy(false);
    }
  }, [action]);

  useEffect(() => {
    void reload();
    const again = () => {
      if (!document.hidden) void reload();
    };
    const timer = seconds ? window.setInterval(again, seconds * 1000) : 0;
    if (seconds) document.addEventListener('visibilitychange', again);
    return () => {
      turn.current++;
      clearInterval(timer);
      document.removeEventListener('visibilitychange', again);
    };
  }, [reload, seconds]);

  return { data, error, busy, reload, setData };
}
