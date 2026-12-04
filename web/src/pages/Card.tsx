import { useEffect, useState } from 'react';
import { api } from '../api';

export function Card() {
  const [card, setCard] = useState<Record<string, unknown> | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    api
      .getCard()
      .then(setCard)
      .catch((e) => setErr(e instanceof Error ? e.message : 'Validity Card not generated yet'));
  }, []);

  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-lg font-bold text-slate-100">Validity Card</h1>
      {err ? (
        <div className="rounded-xl border border-amber-500/40 bg-amber-950/40 p-4 text-sm text-amber-200">
          {err}
        </div>
      ) : !card ? (
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-6 text-sm text-slate-400">
          Loading Validity Card…
        </div>
      ) : (
        <pre className="overflow-auto rounded-xl border border-slate-800 bg-slate-900/70 p-4 font-mono text-xs text-slate-200">
          {JSON.stringify(card, null, 2)}
        </pre>
      )}
    </div>
  );
}
