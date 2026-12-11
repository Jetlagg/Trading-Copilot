// เปลี่ยนหน้าด้วย hash (#/stock/PTT.BK) ไม่ต้องใช้ router และใช้ปุ่มย้อนกลับของเบราว์เซอร์ได้
export type Route = { page: 'list' } | { page: 'stock'; symbol: string };

// รูปแบบเดียวกับ SYMBOL_RE ฝั่ง Python
const SYMBOL_RE = /^[A-Z0-9][A-Z0-9-]{0,9}(\.BK)?$/;

export function parseRoute(hash: string): Route {
  const encoded = /^#\/stock\/([^/]+)$/.exec(hash)?.[1];
  if (encoded) {
    let symbol = '';
    try {
      symbol = decodeURIComponent(encoded).toUpperCase();
    } catch {
      // hash ที่ encode ผิดรูปแบบ กลับไปหน้ารายการ
    }
    if (SYMBOL_RE.test(symbol)) return { page: 'stock', symbol };
  }
  return { page: 'list' };
}

export function stockHref(symbol: string): string {
  return `#/stock/${encodeURIComponent(symbol)}`;
}
