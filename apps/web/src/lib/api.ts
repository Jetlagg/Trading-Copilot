// โครงข้อมูลตรงกับ copilot_ai.quotes.Quote ฝั่ง Python
export type Market = 'SET' | 'US';

export interface Quote {
  symbol: string;
  name: string;
  market: Market;
  currency: string;
  close: number | null;
  prev_close: number | null;
  change: number | null;
  change_pct: number | null;
  as_of: string | null;
}

export interface QuotesResponse {
  source: string;
  generated_at: string;
  quotes: Quote[];
}

const API_URL = import.meta.env.VITE_API_URL as string | undefined;

export async function fetchQuotes(signal?: AbortSignal): Promise<QuotesResponse> {
  if (!API_URL) throw new Error('ยังไม่ได้ตั้งค่า VITE_API_URL');
  const res = await fetch(`${API_URL}/ai/quotes`, { signal });
  if (!res.ok) throw new Error(`API ตอบกลับ ${res.status}`);
  return (await res.json()) as QuotesResponse;
}
