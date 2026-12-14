import { type FormEvent, type KeyboardEvent, useEffect, useState } from 'react';
import { ApiError, addToWatchlist, type Asset, type Market, searchAssets } from '../lib/api';
import { tickerOf, watchlistErrorMessage } from '../lib/format';
import { isSearchable, moveIndex, normalizeQuery, SEARCH_DEBOUNCE_MS } from '../lib/search';

type Status =
  | { kind: 'idle' }
  | { kind: 'saving' }
  | { kind: 'error'; message: string }
  | { kind: 'added'; name: string };

type Suggestions =
  | { kind: 'none' }
  | { kind: 'loading' }
  | { kind: 'ready'; results: Asset[] }
  | { kind: 'failed' };

const LIST_ID = 'stock-search-results';

function errorMessage(error: unknown): string {
  return error instanceof ApiError
    ? watchlistErrorMessage(error.status, error.detail)
    : watchlistErrorMessage(null);
}

// ช่องเพิ่มหุ้น: พิมพ์ชื่อย่อหรือชื่อบริษัท แล้วเลือกจากรายการที่ค้นเจอ
// ถ้าค้นไม่เจอ ยังพิมพ์ชื่อย่อ + เลือกตลาด แล้วกด "เพิ่ม" แบบเดิมได้
export function AddStockForm({ existing, onAdded }: { existing: string[]; onAdded: () => void }) {
  const [text, setText] = useState('');
  const [market, setMarket] = useState<Market>('SET');
  const [status, setStatus] = useState<Status>({ kind: 'idle' });
  const [suggestions, setSuggestions] = useState<Suggestions>({ kind: 'none' });
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);

  const query = normalizeQuery(text);

  // ค้นเมื่อหยุดพิมพ์ และยกเลิกคำขอเก่าเมื่อพิมพ์ต่อ (ผลจึงไม่สลับกัน)
  useEffect(() => {
    if (!isSearchable(query)) {
      setSuggestions({ kind: 'none' });
      return;
    }
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      setSuggestions({ kind: 'loading' });
      searchAssets(query, controller.signal)
        .then((data) => setSuggestions({ kind: 'ready', results: data.results }))
        .catch(() => {
          if (!controller.signal.aborted) setSuggestions({ kind: 'failed' });
        });
    }, SEARCH_DEBOUNCE_MS);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [query]);

  useEffect(() => setActive(-1), [suggestions]);

  const add = (ticker: string, mkt: Market) => {
    if (status.kind === 'saving') return;
    setStatus({ kind: 'saving' });
    setOpen(false);
    addToWatchlist(ticker, mkt)
      .then((asset) => {
        setStatus({ kind: 'added', name: `${tickerOf(asset.symbol)} (${asset.name})` });
        setText('');
        onAdded();
      })
      .catch((error: unknown) => {
        console.error(error);
        setStatus({ kind: 'error', message: errorMessage(error) });
      });
  };

  const results = suggestions.kind === 'ready' ? suggestions.results : [];
  const showList = open && suggestions.kind !== 'none';
  const choose = (asset: Asset) => {
    if (!existing.includes(asset.symbol)) add(tickerOf(asset.symbol), asset.market);
  };

  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      setOpen(true);
      setActive((i) => moveIndex(i, event.key === 'ArrowDown' ? 1 : -1, results.length));
    } else if (event.key === 'Escape') {
      setOpen(false);
    } else if (event.key === 'Enter' && showList && results[active]) {
      event.preventDefault();
      choose(results[active]);
    }
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (query) add(query, market);
  };

  return (
    <form onSubmit={submit} className="mt-6 rounded-lg border border-slate-200 bg-white p-3">
      <label htmlFor="add-ticker" className="text-sm font-semibold">
        เพิ่มหุ้นใน watchlist
      </label>
      <div className="relative mt-2 flex gap-2">
        <input
          id="add-ticker"
          value={text}
          onChange={(e) => {
            setText(e.target.value);
            setOpen(true);
          }}
          onFocus={() => setOpen(true)}
          onBlur={() => setOpen(false)}
          onKeyDown={onKeyDown}
          placeholder="ชื่อย่อหรือชื่อบริษัท เช่น kasikorn, AAPL"
          maxLength={30}
          autoComplete="off"
          role="combobox"
          aria-expanded={showList}
          aria-controls={LIST_ID}
          aria-autocomplete="list"
          aria-activedescendant={active >= 0 ? `${LIST_ID}-${active}` : undefined}
          className="min-w-0 flex-1 rounded-md border border-slate-300 px-3 py-1.5 text-sm"
        />
        <select
          value={market}
          onChange={(e) => setMarket(e.target.value as Market)}
          aria-label="ตลาด (ใช้เมื่อเพิ่มด้วยชื่อย่อโดยตรง)"
          className="rounded-md border border-slate-300 bg-white px-2 py-1.5 text-sm"
        >
          <option value="SET">SET</option>
          <option value="US">US</option>
        </select>
        <button
          type="submit"
          disabled={status.kind === 'saving' || !query}
          className="rounded-md bg-slate-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-slate-700 disabled:opacity-50"
        >
          {status.kind === 'saving' ? 'กำลังเพิ่ม…' : 'เพิ่ม'}
        </button>

        {showList && (
          <ul
            id={LIST_ID}
            role="listbox"
            aria-label="ผลการค้นหาหุ้น"
            className="absolute top-full right-0 left-0 z-10 mt-1 max-h-72 overflow-auto rounded-md border border-slate-200 bg-white text-sm shadow-lg"
          >
            {suggestions.kind === 'loading' && <li className="px-3 py-2 text-slate-500">กำลังค้นหา…</li>}
            {suggestions.kind === 'failed' && (
              <li className="px-3 py-2 text-slate-500">ค้นหาไม่สำเร็จ ลองพิมพ์ชื่อย่อแล้วกด "เพิ่ม"</li>
            )}
            {suggestions.kind === 'ready' && results.length === 0 && (
              <li className="px-3 py-2 text-slate-500">
                ไม่พบหุ้นในตลาด SET หรือ US (ค้นด้วยชื่อภาษาอังกฤษ)
              </li>
            )}
            {results.map((asset, i) => {
              const added = existing.includes(asset.symbol);
              return (
                <li
                  key={asset.symbol}
                  id={`${LIST_ID}-${i}`}
                  role="option"
                  aria-selected={i === active}
                  aria-disabled={added}
                  // mousedown ก่อน blur ของช่องพิมพ์ ไม่งั้นรายการปิดก่อนคลิกติด
                  onMouseDown={(e) => e.preventDefault()}
                  onClick={() => choose(asset)}
                  className={`flex cursor-pointer items-center gap-2 px-3 py-2 ${
                    i === active ? 'bg-slate-100' : ''
                  } ${added ? 'cursor-default text-slate-400' : 'hover:bg-slate-50'}`}
                >
                  <span className="w-16 shrink-0 font-semibold">{tickerOf(asset.symbol)}</span>
                  <span className="min-w-0 flex-1 truncate">{asset.name}</span>
                  <span className="shrink-0 text-xs text-slate-500">{added ? '✓ มีแล้ว' : asset.market}</span>
                </li>
              );
            })}
          </ul>
        )}
      </div>
      <p className="mt-2 min-h-4 text-xs" aria-live="polite">
        {status.kind === 'error' && <span className="text-red-700">{status.message}</span>}
        {status.kind === 'added' && <span className="text-emerald-700">เพิ่ม {status.name} แล้ว</span>}
      </p>
    </form>
  );
}
