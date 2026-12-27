import { useEffect, useState } from 'react';
import { Header } from './components/layout/Header.tsx';
import { Sidebar } from './components/layout/Sidebar.tsx';
import { DEMO } from './lib/api.ts';
import { useLive } from './lib/hooks.ts';
import { PAGES } from './pages/index.ts';

const current = () => PAGES.find((page) => `#/${page.id}` === location.hash) ?? PAGES[0];

export function App() {
  const { snapshot, state } = useLive();
  const [page, setPage] = useState(current);
  const [menu, setMenu] = useState(false);

  useEffect(() => {
    const change = () => {
      setPage(current());
      setMenu(false);
      window.scrollTo(0, 0);
    };
    window.addEventListener('hashchange', change);
    return () => window.removeEventListener('hashchange', change);
  }, []);
  useEffect(() => {
    document.title = `${page.title} · ${snapshot?.name ?? 'vnavhomelab'}`;
  }, [page, snapshot?.name]);

  return (
    <>
      <Sidebar page={page} snapshot={snapshot} open={menu} onClose={() => setMenu(false)} />
      <div className="lg:pl-64">
        {DEMO && (
          <p className="bg-amber-300 px-4 py-2 text-center text-sm font-medium text-slate-950">
            Demo: every value here is made up in your browser. No Raspberry Pi is connected.
          </p>
        )}
        <Header title={page.title} state={state} onMenu={() => setMenu(true)} />
        <main className="mx-auto max-w-7xl p-4 md:p-6 lg:p-8">
          <page.show snapshot={snapshot} />
        </main>
      </div>
    </>
  );
}
