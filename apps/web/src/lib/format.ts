const MISSING = '–';

const priceFormat = new Intl.NumberFormat('en-US', {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

export type Direction = 'up' | 'down' | 'flat' | 'none';

export function formatPrice(value: number | null): string {
  return value === null ? MISSING : priceFormat.format(value);
}

// ใส่ + หรือ − นำหน้าเสมอ ผู้ใช้จึงไม่ต้องดูจากสีอย่างเดียว
function withSign(value: number, text: string): string {
  if (value > 0) return `+${text}`;
  if (value < 0) return `−${text}`;
  return text;
}

export function formatChange(value: number | null): string {
  return value === null ? MISSING : withSign(value, priceFormat.format(Math.abs(value)));
}

export function formatPercent(value: number | null): string {
  return value === null ? MISSING : withSign(value, `${priceFormat.format(Math.abs(value))}%`);
}

export function direction(value: number | null): Direction {
  if (value === null) return 'none';
  if (value > 0) return 'up';
  if (value < 0) return 'down';
  return 'flat';
}

// "2026-12-04" -> "4 ธ.ค. 2026" (ค.ศ. ให้ตรงกับ TradingView)
export function formatDate(isoDate: string | null): string {
  if (!isoDate) return MISSING;
  const [year, month, day] = isoDate.split('-').map(Number);
  if (!year || !month || !day) return MISSING;
  return new Intl.DateTimeFormat('th-TH-u-ca-gregory', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    timeZone: 'UTC',
  }).format(new Date(Date.UTC(year, month - 1, day)));
}

export type RsiZone = 'oversold' | 'neutral' | 'overbought';

// เกณฑ์เดียวกับที่ prompt อธิบาย (ตั้งแต่ 70 ขึ้นไป / ตั้งแต่ 30 ลงมา)
export function rsiZone(value: number | null): RsiZone | null {
  if (value === null) return null;
  if (value >= 70) return 'overbought';
  if (value <= 30) return 'oversold';
  return 'neutral';
}

export const RSI_ZONE_LABEL: Record<RsiZone, string> = {
  oversold: 'โซน oversold',
  neutral: 'โซนกลาง',
  overbought: 'โซน overbought',
};

// ข้อความเมื่อเรียก API วิเคราะห์ไม่สำเร็จ แยกตาม HTTP status
export function analysisErrorMessage(status: number | null): string {
  if (status === 429) return 'มีคนขอวิเคราะห์ถี่เกินไป รอสักครู่แล้วลองใหม่';
  if (status === 400) return 'หุ้นตัวนี้ยังวิเคราะห์ไม่ได้';
  if (status !== null && status >= 500) return 'ดึงข้อมูลหรือวิเคราะห์ไม่สำเร็จ ลองใหม่ภายหลัง';
  return 'เชื่อมต่อไม่สำเร็จ ตรวจอินเทอร์เน็ตแล้วลองใหม่';
}

// ข้อความเมื่อเพิ่ม/ลบหุ้นไม่สำเร็จ ใช้ข้อความจาก API ถ้ามี (เช่น "ไม่พบหุ้น…", "อยู่ใน watchlist แล้ว")
export function watchlistErrorMessage(status: number | null, detail?: string): string {
  if (status === 429) return 'ทำรายการถี่เกินไป รอสักครู่แล้วลองใหม่';
  if (status !== null && status < 500 && detail) return detail;
  if (status !== null && status >= 500) return 'ทำรายการไม่สำเร็จ ลองใหม่ภายหลัง';
  return 'เชื่อมต่อไม่สำเร็จ ตรวจอินเทอร์เน็ตแล้วลองใหม่';
}

export const CHANGE_COLOR: Record<Direction, string> = {
  up: 'text-emerald-700',
  down: 'text-red-700',
  flat: 'text-slate-500',
  none: 'text-slate-400',
};

// "PTT.BK" -> "PTT" (ชื่อที่คนไทยคุ้น) หุ้น US คงเดิม
export function tickerOf(symbol: string): string {
  return symbol.replace(/.BK$/, '');
}
