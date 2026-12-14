// กติกาเดียวกับฝั่ง API (handlers/search.py) ตรวจก่อนส่ง ไม่ยิงคำขอที่รู้ว่าจะโดนปฏิเสธ
const QUERY_RE = /^[A-Za-z0-9][A-Za-z0-9 .&-]{1,29}$/;

export const SEARCH_DEBOUNCE_MS = 300;

export function normalizeQuery(raw: string): string {
  return raw.trim().replace(/\s+/g, ' ');
}

export function isSearchable(query: string): boolean {
  return QUERY_RE.test(query);
}

// เลื่อนรายการที่เลือกด้วยลูกศร วนรอบหัวท้าย (-1 = ยังไม่เลือก)
export function moveIndex(current: number, delta: 1 | -1, length: number): number {
  if (length === 0) return -1;
  if (current < 0) return delta === 1 ? 0 : length - 1;
  return (current + delta + length) % length;
}
