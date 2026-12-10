import { describe, expect, it } from 'vitest';
import type { HistoryBar } from './api';
import { barAt, lastChange, sliceRange, toCandles, toLine } from './chart';
import { parseRoute, stockHref } from './route';

function bar(date: string, close: number | null, extra: Partial<HistoryBar> = {}): HistoryBar {
  return {
    date,
    open: close,
    high: close,
    low: close,
    close,
    sma_20: null,
    sma_50: null,
    sma_200: null,
    rsi_14: null,
    ...extra,
  };
}

describe('sliceRange', () => {
  const bars = [bar('2025-12-05', 1), bar('2026-06-08', 2), bar('2026-09-07', 3), bar('2026-12-04', 4)];

  it('นับย้อนจากแท่งล่าสุด', () => {
    expect(sliceRange(bars, '1M').map((b) => b.date)).toEqual(['2026-12-04']);
    expect(sliceRange(bars, '3M').map((b) => b.date)).toEqual(['2026-09-07', '2026-12-04']);
    expect(sliceRange(bars, '6M').map((b) => b.date)).toEqual(['2026-06-08', '2026-09-07', '2026-12-04']);
    expect(sliceRange(bars, '1Y')).toHaveLength(4);
  });

  it('ไม่มีข้อมูลคืนรายการว่าง', () => {
    expect(sliceRange([], '1Y')).toEqual([]);
  });
});

describe('toCandles / toLine', () => {
  it('ข้ามจุดที่ไม่มีข้อมูล', () => {
    const bars = [bar('2026-12-03', null), bar('2026-12-04', 38.2, { sma_20: 37.8 })];
    expect(toCandles(bars)).toEqual([{ time: '2026-12-04', open: 38.2, high: 38.2, low: 38.2, close: 38.2 }]);
    expect(toLine(bars, 'sma_20')).toEqual([{ time: '2026-12-04', value: 37.8 }]);
    expect(toLine(bars, 'rsi_14')).toEqual([]);
  });
});

describe('lastChange', () => {
  it('คำนวณจากสองแท่งล่าสุด', () => {
    const r = lastChange([bar('2026-12-04', 38.2), bar('2026-12-08', 38.4)]);
    expect(r.close).toBe(38.4);
    expect(r.change).toBeCloseTo(0.2);
    expect(r.changePct).toBeCloseTo(0.5236, 3);
  });

  it('มีแท่งเดียวไม่มีการเปลี่ยนแปลง', () => {
    expect(lastChange([bar('2026-12-04', 38.2)])).toEqual({ close: 38.2, change: null, changePct: null });
  });
});

describe('parseRoute / stockHref', () => {
  it.each([
    ['', { page: 'list' }],
    ['#/', { page: 'list' }],
    ['#/stock/PTT.BK', { page: 'stock', symbol: 'PTT.BK' }],
    ['#/stock/brk-b', { page: 'stock', symbol: 'BRK-B' }],
    ['#/stock/..%2F..', { page: 'list' }],
    ['#/stock/%E0%A4%A', { page: 'list' }],
    ['#/stock/PTT.BK/extra', { page: 'list' }],
  ] as const)('%s', (hash, expected) => {
    expect(parseRoute(hash)).toEqual(expected);
  });

  it('สร้างลิงก์ที่อ่านกลับได้', () => {
    expect(parseRoute(stockHref('PTT.BK'))).toEqual({ page: 'stock', symbol: 'PTT.BK' });
  });
});

describe('barAt', () => {
  const bars = [bar('2026-12-04', 38.2), bar('2026-12-08', 38.4)];

  it('หาแท่งตามวันที่ ไม่มีวันที่หรือไม่พบใช้แท่งล่าสุด', () => {
    expect(barAt(bars, '2026-12-04')?.close).toBe(38.2);
    expect(barAt(bars, null)?.date).toBe('2026-12-08');
    expect(barAt(bars, '2026-01-01')?.date).toBe('2026-12-08');
    expect(barAt([], null)).toBeUndefined();
  });
});
