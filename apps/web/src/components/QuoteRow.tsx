import { useState } from 'react';
import { useAnalysis } from '../hooks/useAnalysis';
import type { Quote } from '../lib/api';
import { CHANGE_COLOR, direction, formatChange, formatPercent, formatPrice, tickerOf } from '../lib/format';
import { stockHref } from '../lib/route';
import { AnalysisPanel } from './AnalysisPanel';

export function QuoteRow({ quote }: { quote: Quote }) {
  const dir = direction(quote.change);
  const ticker = tickerOf(quote.symbol);
  const panelId = `analysis-${ticker}`;

  const [open, setOpen] = useState(false);
  const analysis = useAnalysis(quote.symbol);

  // เรียก API เฉพาะครั้งแรกที่กด พับแล้วกางใหม่ใช้ผลเดิม (ประหยัดโควตา AI)
  const toggle = () => {
    if (!open && analysis.state.status === 'idle') analysis.load();
    setOpen(!open);
  };

  return (
    <li>
      <div className="flex items-center justify-between gap-3 px-4 py-3">
        <a href={stockHref(quote.symbol)} className="group min-w-0">
          <p className="font-semibold group-hover:underline">
            {ticker} <span className="text-slate-400">›</span>
          </p>
          <p className="truncate text-xs text-slate-500">{quote.name}</p>
        </a>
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
      {open && <AnalysisPanel id={panelId} state={analysis.state} onRetry={analysis.load} />}
    </li>
  );
}
