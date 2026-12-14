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

// โครงข้อมูลตรงกับ watchlist ใน DynamoDB (copilot_ai.watchlist.Asset)
export interface Asset {
  symbol: string;
  name: string;
  market: Market;
  currency: string;
}

// แท่งราคารายวันพร้อม indicator (copilot_ai.history) ค่าที่ข้อมูลยังไม่พอเป็น null
export interface HistoryBar {
  date: string;
  open: number | null;
  high: number | null;
  low: number | null;
  close: number | null;
  sma_20: number | null;
  sma_50: number | null;
  sma_200: number | null;
  rsi_14: number | null;
}

export interface HistoryResponse extends Asset {
  generated_at: string;
  as_of: string;
  bars: HistoryBar[];
}

// เก็บ HTTP status และข้อความ error จาก API ไว้ให้หน้าเว็บเลือกข้อความที่เหมาะกับสาเหตุ
export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly detail?: string,
  ) {
    super(`API ตอบกลับ ${status}`);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  if (!API_URL) throw new Error('ยังไม่ได้ตั้งค่า VITE_API_URL');
  const res = await fetch(`${API_URL}${path}`, init);
  if (!res.ok) {
    let detail: string | undefined;
    try {
      const body: unknown = await res.json();
      if (body && typeof body === 'object' && 'error' in body && typeof body.error === 'string') {
        detail = body.error;
      }
    } catch {
      // body ไม่ใช่ JSON ใช้แค่ status
    }
    throw new ApiError(res.status, detail);
  }
  return (await res.json()) as T;
}

export function fetchQuotes(signal?: AbortSignal): Promise<QuotesResponse> {
  return request('/ai/quotes', { signal });
}

export function fetchAnalysis(symbol: string, signal?: AbortSignal): Promise<Analysis> {
  return request(`/ai/analyze?symbol=${encodeURIComponent(symbol)}`, { signal });
}

export function fetchHistory(symbol: string, signal?: AbortSignal): Promise<HistoryResponse> {
  return request(`/ai/history?symbol=${encodeURIComponent(symbol)}`, { signal });
}

export function addToWatchlist(ticker: string, market: Market): Promise<Asset> {
  return request('/ai/watchlist', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ ticker, market }),
  });
}

export function removeFromWatchlist(symbol: string): Promise<{ removed: string }> {
  return request(`/ai/watchlist/${encodeURIComponent(symbol)}`, { method: 'DELETE' });
}

export interface SearchResponse {
  query: string;
  results: Asset[];
}

export function searchAssets(query: string, signal?: AbortSignal): Promise<SearchResponse> {
  return request(`/ai/search?q=${encodeURIComponent(query)}`, { signal });
}
