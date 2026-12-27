import { createContext, type ReactNode, useCallback, useContext, useMemo, useState } from 'react';
import { api, DEMO, rememberKey } from './api.ts';

interface KeyState {
  /** Whether a key is entered that the server has accepted. */
  open: boolean;
  unlock: (key: string) => Promise<void>;
  lock: () => void;
}

const NAME = 'vnavhomelab-key';
const KeyContext = createContext<KeyState | null>(null);

/** The admin key stays in this tab and is gone when the tab is closed. */
export function KeyProvider({ children }: { children: ReactNode }) {
  const [key, setKey] = useState(() => (DEMO ? 'demo' : sessionStorage.getItem(NAME) ?? ''));

  const lock = useCallback(() => {
    sessionStorage.removeItem(NAME);
    setKey('');
  }, []);
  const unlock = useCallback(async (candidate: string) => {
    await api.checkKey(candidate);
    if (!DEMO) sessionStorage.setItem(NAME, candidate);
    setKey(candidate);
  }, []);

  rememberKey(key, lock);
  const state = useMemo(() => ({ open: key !== '', unlock, lock }), [key, unlock, lock]);
  return <KeyContext value={state}>{children}</KeyContext>;
}

export function useKey(): KeyState {
  return useContext(KeyContext)!;
}
