import { useCallback, useEffect, useState } from 'react';
import { AddStockForm } from '../components/AddStockForm';
import { QuoteRow } from '../components/QuoteRow';
import { fetchQuotes, type Market, type Quote } from '../lib/api';
import { formatDate } from '../lib/format';

type State =
  | { status: 'loading' }
  | { status: 'error' }
  | { status: 'ready'; quotes: Quote[] };

const SECTIONS: { market: Market; title: string }[] = [
  { market: 'SET', title: 'หุ้นไทย (SET)' },
  { market: 'US', title: 'หุ้นอเมริกา (US)' },
];

// วันที่ล่าสุดของกลุ่ม (ทุกตัวในตลาดเดียวกันควรเป็นวันเดียวกัน)
function latestDate(quotes: Quote[]): string | null {
  return quotes.reduce<string | null>(
    (latest, q) => (q.as_of && (!latest || q.as_of > latest) ? q.as_of : latest),
    null,
  );
}

export function WatchlistPage() {
  const [state, setState] = useState<State>({ status: 'loading' });

  const load = useCallback((signal?: AbortSignal) => {
    setState({ status: 'loading' });
    fetchQuotes(signal)
      .then((data) => setState({ status: 'ready', quotes: data.quotes }))
      .catch((error: unknown) => {
        if (signal?.aborted) return;
        console.error(error);
        setState({ status: 'error' });
      });
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    load(controller.signal);
    return () => controller.abort();
  }, [load]);

  return (
    <>
      <AddStockForm
        existing={state.status === 'ready' ? state.quotes.map((q) => q.symbol) : []}
        onAdded={() => load()}
      />
      <WatchlistContent state={state} onRetry={() => load()} />
    </>
  );
}

function WatchlistContent({ state, onRetry }: { state: State; onRetry: () => void }) {
  if (state.status === 'loading') {
    return <p className="mt-6 text-slate-500">กำลังโหลดราคา…</p>;
  }

  if (state.status === 'error') {
    return (
      <div className="mt-6 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800">
        <p>ดึงข้อมูลราคาไม่สำเร็จ</p>
        <button
          type="button"
          onClick={onRetry}
          className="mt-3 rounded-md bg-red-700 px-3 py-1.5 font-medium text-white hover:bg-red-800"
        >
          ลองใหม่
        </button>
      </div>
    );
  }

  if (state.quotes.length === 0) {
    return <p className="mt-6 text-sm text-slate-500">ยังไม่มีหุ้นใน watchlist เพิ่มหุ้นจากช่องด้านบนได้เลย</p>;
  }

  return (
    <div className="mt-6 space-y-6">
      {SECTIONS.map(({ market, title }) => {
        const quotes = state.quotes.filter((q) => q.market === market);
        return (
          <section key={market}>
            <div className="mb-2 flex items-baseline justify-between">
              <h2 className="font-semibold">{title}</h2>
              <p className="text-xs text-slate-500">ราคาปิด ณ {formatDate(latestDate(quotes))}</p>
            </div>
            <ul className="divide-y divide-slate-100 rounded-lg border border-slate-200 bg-white">
              {quotes.map((quote) => (
                <QuoteRow key={quote.symbol} quote={quote} />
              ))}
            </ul>
          </section>
        );
      })}
    </div>
  );
}
