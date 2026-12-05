import type { Quote } from '../lib/api';
import { type Direction, direction, formatChange, formatPercent, formatPrice } from '../lib/format';

const CHANGE_COLOR: Record<Direction, string> = {
  up: 'text-emerald-700',
  down: 'text-red-700',
  flat: 'text-slate-500',
  none: 'text-slate-400',
};

export function QuoteRow({ quote }: { quote: Quote }) {
  const dir = direction(quote.change);
  const ticker = quote.symbol.replace(/\.BK$/, '');

  return (
    <li className="flex items-center justify-between gap-3 px-4 py-3">
      <div className="min-w-0">
        <p className="font-semibold">{ticker}</p>
        <p className="truncate text-xs text-slate-500">{quote.name}</p>
      </div>
      <div className="text-right tabular-nums">
        {quote.close === null ? (
          <p className="text-sm text-slate-400">ไม่มีข้อมูล</p>
        ) : (
          <>
            <p className="font-semibold">
              {formatPrice(quote.close)} <span className="text-xs font-normal text-slate-500">{quote.currency}</span>
            </p>
            <p className={`text-sm ${CHANGE_COLOR[dir]}`}>
              {formatChange(quote.change)} ({formatPercent(quote.change_pct)})
            </p>
          </>
        )}
      </div>
    </li>
  );
}
