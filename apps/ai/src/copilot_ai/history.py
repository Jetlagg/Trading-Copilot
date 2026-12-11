"""ข้อมูลสำหรับวาดกราฟ: แท่งราคารายวัน + เส้น SMA/RSI ทุกจุด

ใช้สูตรเดียวกับ indicators.technical (ที่ยืนยันกับ TradingView แล้ว)
จุดสุดท้ายของกราฟจึงตรงกับตัวเลขในผลวิเคราะห์
"""

import math

import pandas as pd

from copilot_ai.indicators.technical import RSI_PERIOD, SMA_WINDOWS, rsi, sma
from copilot_ai.numbers import round_half_up

# แสดงย้อนหลัง 1 ปี (หน้าเว็บตัดเป็น 3 เดือน / 6 เดือนเอง) แต่คำนวณจากข้อมูลที่ยาวกว่า
# เพื่อให้ SMA 200 มีค่าตั้งแต่จุดแรกของกราฟ
DISPLAY_DAYS = 365


def _value(x: float, places: int) -> float | None:
    return None if x is None or math.isnan(x) else round_half_up(float(x), places)


def build_history(ohlc: pd.DataFrame, display_days: int = DISPLAY_DAYS) -> list[dict]:
    """แปลง DataFrame (open, high, low, close) เป็นรายการแท่งราคาพร้อม indicator

    ค่า indicator ที่ข้อมูลยังไม่พอคำนวณเป็น None
    """
    ohlc = ohlc.dropna(subset=["close"])
    if ohlc.empty:
        return []

    closes = ohlc["close"]
    lines = {f"sma_{w}": sma(closes, w) for w in SMA_WINDOWS}
    lines[f"rsi_{RSI_PERIOD}"] = rsi(closes)

    start = pd.Timestamp(ohlc.index[-1]) - pd.Timedelta(days=display_days)
    bars = []
    for i, (ts, row) in enumerate(ohlc.iterrows()):
        if pd.Timestamp(ts) <= start:
            continue
        bar = {
            "date": pd.Timestamp(ts).strftime("%Y-%m-%d"),
            "open": _value(row["open"], 4),
            "high": _value(row["high"], 4),
            "low": _value(row["low"], 4),
            "close": _value(row["close"], 4),
        }
        for name, series in lines.items():
            bar[name] = _value(series.iloc[i], 2 if name.startswith("rsi") else 4)
        bars.append(bar)
    return bars
