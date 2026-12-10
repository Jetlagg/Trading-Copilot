import type { HistoryBar } from './api';

export type RangeKey = '1M' | '3M' | '6M' | '1Y';

export const RANGES: { key: RangeKey; label: string; days: number }[] = [
  { key: '1M', label: '1 เดือน', days: 30 },
  { key: '3M', label: '3 เดือน', days: 91 },
  { key: '6M', label: '6 เดือน', days: 182 },
  { key: '1Y', label: '1 ปี', days: 365 },
];

function dayNumber(isoDate: string): number {
  const [y = 0, m = 1, d = 1] = isoDate.split('-').map(Number);
  return Date.UTC(y, m - 1, d) / 86_400_000;
}

// ตัดเหลือแท่งในช่วงเวลาที่เลือก นับย้อนจากแท่งล่าสุด (ไม่ใช่วันนี้ เพราะตลาดอาจปิด)
export function sliceRange(bars: HistoryBar[], range: RangeKey): HistoryBar[] {
  const last = bars.at(-1);
  if (!last) return bars;
  const days = RANGES.find((r) => r.key === range)?.days ?? 365;
  const start = dayNumber(last.date) - days;
  return bars.filter((bar) => dayNumber(bar.date) > start);
}

export interface CandlePoint {
  time: string;
  open: number;
  high: number;
  low: number;
  close: number;
}

export interface LinePoint {
  time: string;
  value: number;
}

// แท่งที่ข้อมูลไม่ครบวาดไม่ได้ ข้ามไป
export function toCandles(bars: HistoryBar[]): CandlePoint[] {
  return bars.flatMap((b) =>
    b.open === null || b.high === null || b.low === null || b.close === null
      ? []
      : [{ time: b.date, open: b.open, high: b.high, low: b.low, close: b.close }],
  );
}

type LineKey = 'sma_20' | 'sma_50' | 'sma_200' | 'rsi_14';

// ช่วงที่ indicator ยังคำนวณไม่ได้ (null) ไม่วาดเส้น
export function toLine(bars: HistoryBar[], key: LineKey): LinePoint[] {
  return bars.flatMap((b) => {
    const value = b[key];
    return value === null ? [] : [{ time: b.date, value }];
  });
}

// ราคาปิดล่าสุดและการเปลี่ยนแปลงจากวันก่อนหน้า สำหรับหัวหน้าหุ้น
export function lastChange(bars: HistoryBar[]): { close: number | null; change: number | null; changePct: number | null } {
  const closes = bars.map((b) => b.close).filter((c): c is number => c !== null);
  const close = closes.at(-1) ?? null;
  const prev = closes.at(-2) ?? null;
  if (close === null || prev === null || prev === 0) return { close, change: null, changePct: null };
  const change = close - prev;
  return { close, change, changePct: (change / prev) * 100 };
}

// หาแท่งตามวันที่ (ใช้แสดงตัวเลขของแท่งที่ผู้ใช้แตะ/ชี้บนกราฟ)
export function barAt(bars: HistoryBar[], date: string | null): HistoryBar | undefined {
  if (date === null) return bars.at(-1);
  return bars.find((b) => b.date === date) ?? bars.at(-1);
}
