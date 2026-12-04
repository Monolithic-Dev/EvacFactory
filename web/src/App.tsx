import { useEffect, useState } from 'react';
import { api, isStaticMode } from './api';
import { ModeBadge } from './components/ModeBadge';
import { Toasts, type ToastMessage } from './components/Toasts';
import { About } from './pages/About';
import { Card } from './pages/Card';
import { ExamHall } from './pages/ExamHall';
import { Results } from './pages/Results';

type Page = 'exam' | 'results' | 'card' | 'about';

export function App() {
  const [page, setPage] = useState<Page>('exam');
  const [mode, setMode] = useState<'live' | 'replay' | 'static'>(isStaticMode ? 'static' : 'replay');
  const [replayedFallback, setReplayedFallback] = useState(false);
  const [toasts, setToasts] = useState<ToastMessage[]>([]);

  useEffect(() => {
    api
      .getHealth()
      .then((h) => setMode(h.mode))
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
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/80 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-3">
            <span className="text-base font-bold tracking-tight text-white">EvacFactory</span>
            <ModeBadge mode={mode} replayedFallback={replayedFallback} />
          </div>

          <nav aria-label="Primary navigation" className="flex gap-1">
            {(
              [
                ['exam', 'Exam Hall'],
                ['results', 'Results'],
                ['card', 'Validity Card'],
                ['about', 'About'],
              ] as const
            ).map(([k, label]) => (
              <button
                key={k}
                type="button"
                onClick={() => setPage(k)}
                aria-current={page === k ? 'page' : undefined}
                className={`rounded-md px-3 py-1.5 text-xs font-semibold focus:outline-none focus:ring-2 focus:ring-sky-400 ${
                  page === k
                    ? 'bg-sky-600 text-white'
                    : 'text-slate-300 hover:bg-slate-800 hover:text-white'
                }`}
              >
                {label}
              </button>
            ))}
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-5">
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

      <Toasts
        toasts={toasts}
        onDismiss={(id) => setToasts((prev) => prev.filter((t) => t.id !== id))}
      />
    </div>
  );
}

export default App;
