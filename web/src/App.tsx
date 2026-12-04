import { useEffect, useState } from 'react';
import { api, isStaticMode } from './api';
import { ModeBadge } from './components/ModeBadge';
import { Toasts, type ToastMessage } from './components/Toasts';
import { About } from './pages/About';
import { Card } from './pages/Card';
import { ExamHall } from './pages/ExamHall';
import { Results } from './pages/Results';

type Page = 'exam' | 'results' | 'card' | 'about';

const NAV_ITEMS: ReadonlyArray<{ id: Page; label: string; hint: string }> = [
  { id: 'exam', label: 'Exam Hall', hint: 'Interactive floor-plan bench' },
  { id: 'results', label: 'Results', hint: 'GVS & skill-band heatmap' },
  { id: 'card', label: 'Validity Card', hint: 'Dual-oracle audit & bounds' },
  { id: 'about', label: 'Architecture', hint: 'Pipeline & methodology' },
];

export function App() {
  const [page, setPage] = useState<Page>('exam');
  const [mode, setMode] = useState<'live' | 'replay' | 'static'>(isStaticMode ? 'static' : 'replay');
  const [version, setVersion] = useState<string>('1.0.0');
  const [replayedFallback, setReplayedFallback] = useState(false);
  const [toasts, setToasts] = useState<ToastMessage[]>([]);

  useEffect(() => {
    api
      .getHealth()
      .then((h) => {
        setMode(h.mode);
        if (h.version) setVersion(h.version);
      })
      .catch(() => {});
  }, []);

  const addToast = (kind: ToastMessage['kind'], text: string) => {
    const id = Date.now() + Math.floor(Math.random() * 1000);
    setToasts((prev) => [...prev.slice(-3), { id, kind, text }]);
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 5000);
  };

  return (
    <div className="relative flex min-h-screen flex-col bg-[#060913] text-slate-100">
      <div
        aria-hidden="true"
        className="pointer-events-none fixed inset-x-0 top-0 h-80 bg-[radial-gradient(ellipse_at_top,_rgba(14,165,233,0.14),_transparent_70%)]"
      />

      <header className="sticky top-0 z-30 border-b border-slate-800/80 bg-[#070b16]/85 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-sky-500/30 bg-gradient-to-br from-sky-500/20 to-emerald-500/20 shadow-inner shadow-sky-500/10">
              <svg
                viewBox="0 0 24 24"
                className="h-5 w-5 text-sky-300"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
                aria-hidden="true"
              >
                <path d="M4 5h16v14H4z" strokeLinejoin="round" />
                <path d="M4 12h6v7M14 5v7h6" strokeLinecap="round" strokeLinejoin="round" />
                <path d="M16 15l3 2-3 2" strokeLinecap="round" strokeLinejoin="round" className="text-emerald-400" />
              </svg>
            </div>
            <div>
              <div className="flex items-center gap-2.5">
                <span className="text-base font-bold tracking-tight text-white">EvacFactory</span>
                <ModeBadge mode={mode} replayedFallback={replayedFallback} />
              </div>
              <p className="hidden text-[11px] text-slate-400 sm:block">
                Dual-Oracle Visual Task Factory &amp; Counterfactual VLM Benchmark
              </p>
            </div>
          </div>

          <nav
            aria-label="Primary navigation"
            className="flex flex-wrap gap-1 rounded-xl border border-slate-800/90 bg-slate-900/70 p-1"
          >
            {NAV_ITEMS.map((item) => (
              <button
                key={item.id}
                type="button"
                title={item.hint}
                onClick={() => setPage(item.id)}
                aria-current={page === item.id ? 'page' : undefined}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition focus:outline-none focus:ring-2 focus:ring-sky-400 ${
                  page === item.id
                    ? 'bg-gradient-to-r from-sky-600 to-cyan-600 text-white shadow-sm shadow-sky-900/50'
                    : 'text-slate-300 hover:bg-slate-800/80 hover:text-white'
                }`}
              >
                {item.label}
              </button>
            ))}
          </nav>
        </div>
      </header>

      <main className="relative z-10 mx-auto w-full max-w-7xl flex-1 px-4 py-5">
        {page === 'exam' && (
          <ExamHall
            onFallbackReplay={() => setReplayedFallback(true)}
            addToast={addToast}
          />
        )}
        {page === 'results' && <Results />}
        {page === 'card' && <Card />}
        {page === 'about' && <About />}
      </main>

      <footer className="relative z-10 border-t border-slate-800/70 bg-[#070b16]/60 py-3 text-xs text-slate-500">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2 px-4">
          <span>
            EvacFactory v{version} · Dual Oracles (O1 Graph = O2 Pixel ID-Buffer) · 12 Quality Gates
          </span>
          <span>
            Shortcuts: <kbd className="rounded border border-slate-700 bg-slate-900 px-1.5 py-0.5 text-[10px] text-slate-300">O</kbd> overlay ·{' '}
            <kbd className="rounded border border-slate-700 bg-slate-900 px-1.5 py-0.5 text-[10px] text-slate-300">Enter</kbd> flip focused door
          </span>
        </div>
      </footer>

      <Toasts
        toasts={toasts}
        onDismiss={(id) => setToasts((prev) => prev.filter((t) => t.id !== id))}
      />
    </div>
  );
}

export default App;
