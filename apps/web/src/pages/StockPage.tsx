import { useCallback, useEffect, useMemo, useState } from 'react';
import { AnalysisPanel } from '../components/AnalysisPanel';
import { PriceChart } from '../components/PriceChart';
import { useAnalysis } from '../hooks/useAnalysis';
import { ApiError, fetchHistory, type HistoryResponse, removeFromWatchlist } from '../lib/api';
import { lastChange, RANGES, type RangeKey, sliceRange } from '../lib/chart';
import {
  CHANGE_COLOR,
  direction,
  formatChange,
  formatDate,
  formatPercent,
  formatPrice,
  tickerOf,
  watchlistErrorMessage,
} from '../lib/format';

type HistoryState =
  | { status: 'loading' }
  | { status: 'error'; httpStatus: number | null }
  | { status: 'ready'; data: HistoryResponse };

function BackLink() {
  return (
    <a href="#/" className="text-sm text-slate-600 hover:underline">
      ← กลับไปหน้ารายการ
    </a>
  );
}

export function StockPage({ symbol }: { symbol: string }) {
  const [history, setHistory] = useState<HistoryState>({ status: 'loading' });
  const [range, setRange] = useState<RangeKey>('6M');
  const [showAnalysis, setShowAnalysis] = useState(false);
  const [removeError, setRemoveError] = useState<string | null>(null);
  const [removing, setRemoving] = useState(false);
  const analysis = useAnalysis(symbol);

  const load = useCallback(
    (signal?: AbortSignal) => {
      setHistory({ status: 'loading' });
      fetchHistory(symbol, signal)
        .then((data) => setHistory({ status: 'ready', data }))
        .catch((error: unknown) => {
          if (signal?.aborted) return;
          console.error(error);
          setHistory({ status: 'error', httpStatus: error instanceof ApiError ? error.status : null });
        });
    },
    [symbol],
  );

  useEffect(() => {
    const controller = new AbortController();
    load(controller.signal);
    return () => controller.abort();
  }, [load]);

  const bars = history.status === 'ready' ? history.data.bars : null;
  const visibleBars = useMemo(() => (bars ? sliceRange(bars, range) : []), [bars, range]);

  const openAnalysis = () => {
    if (analysis.state.status === 'idle') analysis.load();
    setShowAnalysis(true);
  };

  const remove = () => {
    const ticker = tickerOf(symbol);
    if (!window.confirm(`ลบ ${ticker} ออกจาก watchlist?`)) return;
    setRemoving(true);
    setRemoveError(null);
    removeFromWatchlist(symbol)
      .then(() => {
        window.location.hash = '#/';
      })
      .catch((error: unknown) => {
        console.error(error);
        setRemoveError(
          error instanceof ApiError
            ? watchlistErrorMessage(error.status, error.detail)
            : watchlistErrorMessage(null),
        );
        setRemoving(false);
      });
  };

  if (history.status === 'loading') {
    return (
      <div className="mt-6">
        <BackLink />
        <p className="mt-4 text-slate-500">กำลังโหลดกราฟ {tickerOf(symbol)}… ครั้งแรกอาจใช้เวลาราว 10 วินาที</p>
      </div>
    );
  }

  if (history.status === 'error') {
    const notInList = history.httpStatus === 400;
    return (
      <div className="mt-6">
        <BackLink />
        <div className="mt-4 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800">
          <p>{notInList ? `${symbol} ไม่อยู่ใน watchlist` : 'โหลดข้อมูลกราฟไม่สำเร็จ'}</p>
          {!notInList && (
            <button
              type="button"
              onClick={() => load()}
              className="mt-3 rounded-md bg-red-700 px-3 py-1.5 font-medium text-white hover:bg-red-800"
            >
              ลองใหม่
            </button>
          )}
        </div>
      </div>
    );
  }

  const { data } = history;
  const { close, change, changePct } = lastChange(data.bars);
  const dir = direction(change);

  return (
    <div className="mt-6 space-y-4">
      <BackLink />

      <header className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 className="text-xl font-bold">{tickerOf(data.symbol)}</h2>
          <p className="truncate text-sm text-slate-500">{data.name}</p>
        </div>
        <div className="text-right tabular-nums">
          <p className="text-xl font-semibold">
            {formatPrice(close)} <span className="text-xs font-normal text-slate-500">{data.currency}</span>
          </p>
          <p className={`text-sm ${CHANGE_COLOR[dir]}`}>
            {formatChange(change)} ({formatPercent(changePct)})
          </p>
          <p className="text-xs text-slate-500">ราคาปิด ณ {formatDate(data.as_of)}</p>
        </div>
      </header>

      <section className="rounded-lg border border-slate-200 bg-white p-3">
        <div className="mb-2 flex gap-1" role="group" aria-label="ช่วงเวลาของกราฟ">
          {RANGES.map(({ key, label }) => (
            <button
              key={key}
              type="button"
              onClick={() => setRange(key)}
              aria-pressed={range === key}
              className={`rounded-md px-3 py-1 text-xs font-medium ${
                range === key ? 'bg-slate-900 text-white' : 'border border-slate-300 hover:bg-slate-100'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
        <PriceChart bars={visibleBars} />
      </section>

      <section className="overflow-hidden rounded-lg border border-slate-200 bg-white">
        {showAnalysis ? (
          <AnalysisPanel id="analysis-stock" state={analysis.state} onRetry={analysis.load} />
        ) : (
          <div className="p-4">
            <button
              type="button"
              onClick={openAnalysis}
              className="w-full rounded-md bg-slate-900 px-3 py-2 text-sm font-medium text-white hover:bg-slate-700"
            >
              วิเคราะห์ด้วย AI
            </button>
          </div>
        )}
      </section>

      <section className="pt-2 text-center">
        <button
          type="button"
          onClick={remove}
          disabled={removing}
          className="text-sm text-red-700 hover:underline disabled:opacity-50"
        >
          {removing ? 'กำลังลบ…' : 'ลบออกจาก watchlist'}
        </button>
        {removeError && <p className="mt-1 text-xs text-red-700">{removeError}</p>}
      </section>
    </div>
  );
}
