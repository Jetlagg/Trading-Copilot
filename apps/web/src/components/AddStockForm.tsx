import { type FormEvent, useState } from 'react';
import { ApiError, addToWatchlist, type Market } from '../lib/api';
import { watchlistErrorMessage } from '../lib/format';

type Status = { kind: 'idle' } | { kind: 'saving' } | { kind: 'error'; message: string } | { kind: 'added'; name: string };

export function AddStockForm({ onAdded }: { onAdded: () => void }) {
  const [ticker, setTicker] = useState('');
  const [market, setMarket] = useState<Market>('SET');
  const [status, setStatus] = useState<Status>({ kind: 'idle' });

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!ticker.trim() || status.kind === 'saving') return;
    setStatus({ kind: 'saving' });
    addToWatchlist(ticker.trim(), market)
      .then((asset) => {
        setStatus({ kind: 'added', name: `${asset.symbol} (${asset.name})` });
        setTicker('');
        onAdded();
      })
      .catch((error: unknown) => {
        console.error(error);
        const message =
          error instanceof ApiError
            ? watchlistErrorMessage(error.status, error.detail)
            : watchlistErrorMessage(null);
        setStatus({ kind: 'error', message });
      });
  };

  return (
    <form onSubmit={submit} className="mt-6 rounded-lg border border-slate-200 bg-white p-3">
      <label htmlFor="add-ticker" className="text-sm font-semibold">
        เพิ่มหุ้นใน watchlist
      </label>
      <div className="mt-2 flex gap-2">
        <input
          id="add-ticker"
          value={ticker}
          onChange={(e) => setTicker(e.target.value)}
          placeholder={market === 'SET' ? 'เช่น SCB' : 'เช่น TSLA'}
          maxLength={13}
          autoCapitalize="characters"
          autoComplete="off"
          className="min-w-0 flex-1 rounded-md border border-slate-300 px-3 py-1.5 text-sm uppercase placeholder:normal-case"
        />
        <select
          value={market}
          onChange={(e) => setMarket(e.target.value as Market)}
          aria-label="ตลาด"
          className="rounded-md border border-slate-300 bg-white px-2 py-1.5 text-sm"
        >
          <option value="SET">SET</option>
          <option value="US">US</option>
        </select>
        <button
          type="submit"
          disabled={status.kind === 'saving' || !ticker.trim()}
          className="rounded-md bg-slate-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-slate-700 disabled:opacity-50"
        >
          {status.kind === 'saving' ? 'กำลังตรวจ…' : 'เพิ่ม'}
        </button>
      </div>
      <p className="mt-2 min-h-4 text-xs" aria-live="polite">
        {status.kind === 'error' && <span className="text-red-700">{status.message}</span>}
        {status.kind === 'added' && <span className="text-emerald-700">เพิ่ม {status.name} แล้ว</span>}
      </p>
    </form>
  );
}
