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

// โครงข้อมูลตรงกับ copilot_ai.analysis.Analysis ฝั่ง Python
export type ExplanationStatus = 'ok' | 'blocked' | 'unavailable';

export interface Indicators {
  as_of: string;
  as_of_th: string;
  close: number | null;
  rsi_14: number | null;
  sma_20: number | null;
  sma_50: number | null;
  sma_200: number | null;
  distance_from_sma_20_pct: number | null;
  distance_from_sma_50_pct: number | null;
  distance_from_sma_200_pct: number | null;
  bars_used: number;
}

export interface Analysis {
  generated_at: string;
  symbol: string;
  name: string;
  market: Market;
  currency: string;
  indicators: Indicators;
  explanation: string | null;
  explanation_status: ExplanationStatus;
  model: string | null;
  prompt_version: string;
}

// เก็บ HTTP status ไว้ให้หน้าเว็บเลือกข้อความที่เหมาะกับสาเหตุ
export class ApiError extends Error {
  constructor(readonly status: number) {
    super(`API ตอบกลับ ${status}`);
  }
}

export async function fetchAnalysis(symbol: string, signal?: AbortSignal): Promise<Analysis> {
  if (!API_URL) throw new Error('ยังไม่ได้ตั้งค่า VITE_API_URL');
  const url = `${API_URL}/ai/analyze?symbol=${encodeURIComponent(symbol)}`;
  const res = await fetch(url, { signal });
  if (!res.ok) throw new ApiError(res.status);
  return (await res.json()) as Analysis;
}
