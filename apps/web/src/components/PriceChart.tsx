import {
  CandlestickSeries,
  createChart,
  LineSeries,
  LineStyle,
  type IChartApi,
  type Time,
} from 'lightweight-charts';
import { useEffect, useRef, useState } from 'react';
import type { HistoryBar } from '../lib/api';
import { barAt, toCandles, toLine } from '../lib/chart';
import { formatDate, formatPrice } from '../lib/format';

// สีเส้นใช้ร่วมกับแถบตัวเลขเหนือกราฟ
const LINE_COLORS = {
  sma_20: '#f59e0b',
  sma_50: '#2563eb',
  sma_200: '#db2777',
  rsi_14: '#7c3aed',
} as const;

const SMA_LINES = [
  { key: 'sma_20', label: 'SMA 20' },
  { key: 'sma_50', label: 'SMA 50' },
  { key: 'sma_200', label: 'SMA 200' },
] as const;

// เวลาจาก crosshair อาจมาเป็น string, BusinessDay หรือ timestamp แปลงเป็น "YYYY-MM-DD"
function toIsoDate(time: Time | undefined): string | null {
  if (time === undefined) return null;
  if (typeof time === 'string') return time;
  if (typeof time === 'number') return new Date(time * 1000).toISOString().slice(0, 10);
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${time.year}-${pad(time.month)}-${pad(time.day)}`;
}

// ตัวเลขของแท่งที่แตะ/ชี้ (ไม่ได้แตะ = แท่งล่าสุด)
function BarValues({ bar }: { bar: HistoryBar | undefined }) {
  if (!bar) return null;
  const ohlc = [
    ['เปิด', bar.open],
    ['สูง', bar.high],
    ['ต่ำ', bar.low],
    ['ปิด', bar.close],
  ] as const;
  return (
    <div className="mb-2 space-y-0.5 text-xs tabular-nums">
      <p>
        <span className="font-semibold">{formatDate(bar.date)}</span>
        {ohlc.map(([label, value]) => (
          <span key={label} className="ml-2 text-slate-600">
            {label} <span className="text-slate-900">{formatPrice(value)}</span>
          </span>
        ))}
      </p>
      <p className="flex flex-wrap gap-x-3">
        {SMA_LINES.map(({ key, label }) => (
          <span key={key} style={{ color: LINE_COLORS[key] }}>
            {label} {formatPrice(bar[key])}
          </span>
        ))}
        <span style={{ color: LINE_COLORS.rsi_14 }}>RSI 14 {formatPrice(bar.rsi_14)}</span>
      </p>
    </div>
  );
}

const PRICE_HEIGHT = 300;
const RSI_HEIGHT = 110;

// กราฟแท่งเทียน + SMA 20/50/200 ด้านบน และ RSI 14 (เส้น 30/70) ด้านล่าง
export function PriceChart({ bars }: { bars: HistoryBar[] }) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [hoverDate, setHoverDate] = useState<string | null>(null);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const chart: IChartApi = createChart(container, {
      autoSize: true,
      layout: {
        background: { color: '#ffffff' },
        textColor: '#475569',
        fontSize: 11,
        // โลโก้ TradingView เป็นเงื่อนไขการใช้ไลบรารี (Apache-2.0 + NOTICE) ห้ามปิด
        attributionLogo: true,
      },
      grid: { vertLines: { color: '#f1f5f9' }, horzLines: { color: '#f1f5f9' } },
      rightPriceScale: { borderColor: '#e2e8f0' },
      timeScale: { borderColor: '#e2e8f0' },
      // ใช้นิ้วเลื่อนหน้าเว็บได้ตามปกติบนมือถือ กราฟเลื่อน/ซูมด้วยการลากในแนวนอน
      handleScroll: { vertTouchDrag: false },
    });

    const candles = chart.addSeries(CandlestickSeries, {
      upColor: '#059669',
      downColor: '#dc2626',
      wickUpColor: '#059669',
      wickDownColor: '#dc2626',
      borderVisible: false,
    });
    candles.setData(toCandles(bars));

    for (const { key } of SMA_LINES) {
      const line = chart.addSeries(LineSeries, {
        color: LINE_COLORS[key],
        lineWidth: 2,
        priceLineVisible: false,
        lastValueVisible: false,
        crosshairMarkerVisible: false,
      });
      line.setData(toLine(bars, key));
    }

    const rsi = chart.addSeries(
      LineSeries,
      { color: LINE_COLORS.rsi_14, lineWidth: 2, priceLineVisible: false },
      1,
    );
    rsi.setData(toLine(bars, 'rsi_14'));
    for (const level of [70, 30]) {
      rsi.createPriceLine({
        price: level,
        color: '#94a3b8',
        lineWidth: 1,
        lineStyle: LineStyle.Dashed,
        axisLabelVisible: true,
        title: '',
      });
    }

    const [pricePane, rsiPane] = chart.panes();
    pricePane?.setHeight(PRICE_HEIGHT);
    rsiPane?.setHeight(RSI_HEIGHT);
    chart.timeScale().fitContent();

    setHoverDate(null);
    chart.subscribeCrosshairMove((param) => setHoverDate(toIsoDate(param.time)));

    return () => chart.remove();
  }, [bars]);

  return (
    <div>
      <BarValues bar={barAt(bars, hoverDate)} />
      <div
        ref={containerRef}
        style={{ height: PRICE_HEIGHT + RSI_HEIGHT }}
        role="img"
        aria-label="กราฟราคาแท่งเทียนรายวัน เส้น SMA 20, 50, 200 และ RSI 14"
      />
      <p className="mt-2 text-xs text-slate-500">
        แตะหรือชี้ที่แท่งเพื่อดูตัวเลขของวันนั้น · เส้นประในกราฟ RSI คือระดับ 30 และ 70
      </p>
    </div>
  );
}
