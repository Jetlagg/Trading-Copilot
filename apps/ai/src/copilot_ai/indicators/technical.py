"""Indicator ทางเทคนิค (SMA, RSI) คำนวณให้ตรงกับ TradingView

ตัวเลขทุกตัวคำนวณที่นี่ AI ไม่คำนวณเอง
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from copilot_ai.numbers import round_half_up

SMA_WINDOWS = (20, 50, 200)
RSI_PERIOD = 14


def sma(closes: pd.Series, window: int) -> pd.Series:
    """ค่าเฉลี่ยเคลื่อนที่อย่างง่าย (ta.sma) ช่วงที่ข้อมูลยังไม่ครบ window เป็น NaN"""
    return closes.rolling(window=window, min_periods=window).mean()


def _rma(values: np.ndarray, period: int) -> np.ndarray:
    """ค่าเฉลี่ยแบบ Wilder (ta.rma ของ TradingView)

    ค่าแรกคือค่าเฉลี่ยธรรมดาของ period ค่าแรก จากนั้น rma = (rma ก่อนหน้า * (period - 1) + ค่าใหม่) / period
    """
    out = np.full(len(values), np.nan)
    if len(values) < period:
        return out
    out[period - 1] = values[:period].mean()
    for i in range(period, len(values)):
        out[i] = (out[i - 1] * (period - 1) + values[i]) / period
    return out


def rsi(closes: pd.Series, period: int = RSI_PERIOD) -> pd.Series:
    """RSI แบบ Wilder ตามสูตร ta.rsi ของ TradingView

    ใช้ข้อมูลย้อนหลังยาว (หลายร้อยวัน) ค่าจะนิ่งและตรงกับ TradingView มากขึ้น
    """
    change = closes.diff().to_numpy()[1:]  # แท่งแรกไม่มีการเปลี่ยนแปลง
    up = _rma(np.clip(change, 0, None), period)
    down = _rma(np.clip(-change, 0, None), period)

    with np.errstate(divide="ignore", invalid="ignore"):
        values = 100 - 100 / (1 + up / down)
    # กรณีหารด้วยศูนย์ ทำตาม TradingView: ไม่มีวันลง = 100, มีแต่วันลง = 0
    values = np.where(down == 0, 100.0, np.where(up == 0, 0.0, values))
    values = np.where(np.isnan(up) | np.isnan(down), np.nan, values)

    return pd.Series(np.concatenate([[np.nan], values]), index=closes.index)


def pct_distance(price: float, level: float | None) -> float | None:
    """ราคาอยู่สูง (+) หรือต่ำ (-) กว่าเส้นกี่ %"""
    if level is None or level == 0:
        return None
    return (price - level) / level * 100


def _last(series: pd.Series) -> float | None:
    value = float(series.iloc[-1])
    return None if np.isnan(value) else value


@dataclass(frozen=True)
class TechnicalSnapshot:
    as_of: str  # วันที่ของราคาปิดล่าสุด รูปแบบ YYYY-MM-DD
    close: float
    sma: dict[int, float | None]  # {20: ..., 50: ..., 200: ...} None ถ้าข้อมูลไม่พอ
    distance_pct: dict[int, float | None]  # ราคาห่างจาก SMA แต่ละเส้นกี่ %
    rsi: float | None
    bars: int  # จำนวนวันที่ใช้คำนวณ


def build_snapshot(closes: pd.Series) -> TechnicalSnapshot | None:
    """คำนวณ indicator ของวันล่าสุดจากราคาปิดรายวันที่เรียงจากเก่าไปใหม่"""
    closes = closes.dropna()
    if closes.empty:
        return None

    close = float(closes.iloc[-1])
    sma_values = {w: _last(sma(closes, w)) for w in SMA_WINDOWS}

    return TechnicalSnapshot(
        as_of=pd.Timestamp(closes.index[-1]).strftime("%Y-%m-%d"),
        close=round_half_up(close, 4),
        sma={w: round_half_up(v, 4) for w, v in sma_values.items()},
        distance_pct={w: round_half_up(pct_distance(close, v), 2) for w, v in sma_values.items()},
        rsi=round_half_up(_last(rsi(closes)), 2),
        bars=len(closes),
    )
