import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError, fetchAnalysis, type Quote } from '../lib/api';
import { type Direction, direction, formatChange, formatPercent, formatPrice } from '../lib/format';
import { AnalysisPanel, type AnalysisState } from './AnalysisPanel';

const CHANGE_COLOR: Record<Direction, string> = {
  up: 'text-emerald-700',
  down: 'text-red-700',
  flat: 'text-slate-500',
  none: 'text-slate-400',
};

export function QuoteRow({ quote }: { quote: Quote }) {
  const dir = direction(quote.change);
  const ticker = quote.symbol.replace(/\.BK$/, '');
  const panelId = `analysis-${ticker}`;

  const [open, setOpen] = useState(false);
  const [analysis, setAnalysis] = useState<AnalysisState>({ status: 'idle' });
  const controllerRef = useRef<AbortController | null>(null);

  useEffect(() => () => controllerRef.current?.abort(), []);

  const load = useCallback(() => {
    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;
    setAnalysis({ status: 'loading' });
    fetchAnalysis(quote.symbol, controller.signal)
      .then((data) => setAnalysis({ status: 'ready', analysis: data }))
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        console.error(error);
        setAnalysis({ status: 'error', httpStatus: error instanceof ApiError ? error.status : null });
      });
  }, [quote.symbol]);

  // เรียก API เฉพาะครั้งแรกที่กด พับแล้วกางใหม่ใช้ผลเดิม (ประหยัดโควตา AI)
  const toggle = () => {
    if (!open && analysis.status === 'idle') load();
    setOpen(!open);
  };

  return (
    <li>
      <div className="flex items-center justify-between gap-3 px-4 py-3">
        <div className="min-w-0">
          <p className="font-semibold">{ticker}</p>
          <p className="truncate text-xs text-slate-500">{quote.name}</p>
        </div>
        <div className="flex items-center gap-3">
          <div className="text-right tabular-nums">
            {quote.close === null ? (
              <p className="text-sm text-slate-400">ไม่มีข้อมูล</p>
            ) : (
              <>
                <p className="font-semibold">
                  {formatPrice(quote.close)}{' '}
                  <span className="text-xs font-normal text-slate-500">{quote.currency}</span>
                </p>
                <p className={`text-sm ${CHANGE_COLOR[dir]}`}>
                  {formatChange(quote.change)} ({formatPercent(quote.change_pct)})
                </p>
              </>
            )}
          </div>
          <button
            type="button"
            onClick={toggle}
            aria-expanded={open}
            aria-controls={panelId}
            className="shrink-0 rounded-md border border-slate-300 px-2.5 py-1.5 text-xs font-medium hover:bg-slate-100"
          >
            {open ? 'ซ่อน ▴' : 'วิเคราะห์ ▾'}
          </button>
        </div>
      </div>
      {open && <AnalysisPanel id={panelId} state={analysis} onRetry={load} />}
    </li>
  );
}
