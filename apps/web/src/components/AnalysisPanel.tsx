import type { Analysis } from '../lib/api';
import {
  RSI_ZONE_LABEL,
  analysisErrorMessage,
  formatDate,
  formatPercent,
  formatPrice,
  rsiZone,
} from '../lib/format';

export type AnalysisState =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'error'; httpStatus: number | null }
  | { status: 'ready'; analysis: Analysis };

interface Props {
  id: string;
  state: AnalysisState;
  onRetry: () => void;
}

function RetryButton({ onClick }: { onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="mt-2 rounded-md border border-slate-300 bg-white px-3 py-1 text-xs font-medium hover:bg-slate-100"
    >
      ลองใหม่
    </button>
  );
}

function IndicatorTable({ analysis }: { analysis: Analysis }) {
  const ind = analysis.indicators;
  const smaRows = [
    { label: 'SMA 20 วัน', value: ind.sma_20, distance: ind.distance_from_sma_20_pct },
    { label: 'SMA 50 วัน', value: ind.sma_50, distance: ind.distance_from_sma_50_pct },
    { label: 'SMA 200 วัน', value: ind.sma_200, distance: ind.distance_from_sma_200_pct },
  ];
  const zone = rsiZone(ind.rsi_14);

  return (
    <table className="w-full text-sm tabular-nums">
      <thead>
        <tr className="text-left text-xs text-slate-500">
          <th className="py-1 font-normal">ตัวชี้วัด</th>
          <th className="py-1 text-right font-normal">ค่า</th>
          <th className="py-1 text-right font-normal">ราคาปิดห่างจากเส้น</th>
        </tr>
      </thead>
      <tbody className="divide-y divide-slate-100">
        {smaRows.map((row) => (
          <tr key={row.label}>
            <td className="py-1.5">{row.label}</td>
            <td className="py-1.5 text-right">{formatPrice(row.value)}</td>
            <td className="py-1.5 text-right">{formatPercent(row.distance)}</td>
          </tr>
        ))}
        <tr>
          <td className="py-1.5">RSI 14 วัน</td>
          <td className="py-1.5 text-right">{formatPrice(ind.rsi_14)}</td>
          <td className="py-1.5 text-right text-slate-500">{zone ? RSI_ZONE_LABEL[zone] : '–'}</td>
        </tr>
      </tbody>
    </table>
  );
}

function Explanation({ analysis, onRetry }: { analysis: Analysis; onRetry: () => void }) {
  if (analysis.explanation_status === 'ok' && analysis.explanation) {
    return (
      <div className="mt-3 rounded-md bg-slate-50 p-3">
        <p className="text-xs font-semibold text-slate-600">คำอธิบายจาก AI</p>
        <div className="mt-1 space-y-2 text-sm leading-relaxed">
          {analysis.explanation.split(/\n+/).map((paragraph, i) => (
            <p key={i}>{paragraph}</p>
          ))}
        </div>
        <p className="mt-2 text-xs text-slate-400">
          สร้างโดย AI อาจผิดพลาดได้ ตัวเลขในตารางด้านบนคำนวณด้วยโค้ด ใช้เพื่อการศึกษาเท่านั้น
        </p>
      </div>
    );
  }

  if (analysis.explanation_status === 'blocked') {
    return (
      <p className="mt-3 rounded-md bg-slate-50 p-3 text-sm text-slate-600">
        คำอธิบายจาก AI ไม่ผ่านการตรวจความถูกต้อง จึงไม่แสดง ดูตัวเลขจากตารางด้านบนได้ตามปกติ
      </p>
    );
  }

  return (
    <div className="mt-3 rounded-md bg-slate-50 p-3 text-sm text-slate-600">
      <p>AI ไม่พร้อมใช้งานชั่วคราว ดูตัวเลขจากตารางด้านบนได้ตามปกติ</p>
      <RetryButton onClick={onRetry} />
    </div>
  );
}

export function AnalysisPanel({ id, state, onRetry }: Props) {
  return (
    <div id={id} className="border-t border-slate-100 bg-white px-4 pt-2 pb-4" aria-live="polite">
      {state.status === 'loading' && (
        <p className="py-2 text-sm text-slate-500">กำลังวิเคราะห์… ครั้งแรกอาจใช้เวลาถึง 20 วินาที</p>
      )}

      {state.status === 'error' && (
        <div className="py-2 text-sm text-red-800">
          <p>{analysisErrorMessage(state.httpStatus)}</p>
          <RetryButton onClick={onRetry} />
        </div>
      )}

      {state.status === 'ready' && (
        <>
          <p className="mb-1 text-xs text-slate-500">
            คำนวณจากราคาปิด ณ {formatDate(state.analysis.indicators.as_of)}
          </p>
          <IndicatorTable analysis={state.analysis} />
          <Explanation analysis={state.analysis} onRetry={onRetry} />
        </>
      )}
    </div>
  );
}
