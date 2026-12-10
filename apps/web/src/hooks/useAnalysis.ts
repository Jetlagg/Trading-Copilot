import { useCallback, useEffect, useRef, useState } from 'react';
import type { AnalysisState } from '../components/AnalysisPanel';
import { ApiError, fetchAnalysis } from '../lib/api';

// โหลดผลวิเคราะห์ของหุ้น 1 ตัว เรียก load() เมื่อผู้ใช้กดเท่านั้น (ประหยัดโควตา AI)
export function useAnalysis(symbol: string) {
  const [state, setState] = useState<AnalysisState>({ status: 'idle' });
  const controllerRef = useRef<AbortController | null>(null);

  useEffect(() => () => controllerRef.current?.abort(), []);

  const load = useCallback(() => {
    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;
    setState({ status: 'loading' });
    fetchAnalysis(symbol, controller.signal)
      .then((data) => setState({ status: 'ready', analysis: data }))
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        console.error(error);
        setState({ status: 'error', httpStatus: error instanceof ApiError ? error.status : null });
      });
  }, [symbol]);

  return { state, load };
}
