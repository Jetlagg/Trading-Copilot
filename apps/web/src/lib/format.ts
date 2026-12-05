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
