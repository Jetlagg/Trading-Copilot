"""ดึงราคาปิดรายวันจาก yfinance

ใช้ auto_adjust=False เพื่อให้ได้ราคาปิดดิบ (ปรับเฉพาะ split) ตรงกับที่ TradingView แสดง
ถ้าใช้ค่าเริ่มต้น (auto_adjust=True) ราคาย้อนหลังจะถูกปรับตามเงินปันผลและไม่ตรงกับกราฟทั่วไป
"""

import os
from collections.abc import Iterable

import pandas as pd
import yfinance as yf

from copilot_ai.watchlist import Asset

# Lambda เขียนไฟล์ได้เฉพาะ /tmp ส่วน yfinance เก็บ cache ไว้ที่ home โดยค่าเริ่มต้น
if os.environ.get("AWS_LAMBDA_FUNCTION_NAME"):
    yf.set_tz_cache_location("/tmp/yfinance-cache")


def fetch_daily_closes(symbols: Iterable[str], period: str = "10d") -> dict[str, pd.Series]:
    """คืนราคาปิดรายวันของแต่ละสัญลักษณ์ เรียงจากเก่าไปใหม่ index เป็นวันที่ของตลาดนั้น

    สัญลักษณ์ที่ดึงไม่ได้จะไม่อยู่ใน dict ที่คืน
    """
    symbols = list(symbols)
    df = yf.download(
        symbols,
        period=period,
        interval="1d",
        auto_adjust=False,
        group_by="ticker",
        progress=False,
        # ดึงพร้อมกันหลาย thread ทำให้ cache (sqlite) ของ yfinance ล็อกและบางตัวดึงไม่ได้
        threads=False,
    )

    closes: dict[str, pd.Series] = {}
    for symbol in symbols:
        if symbol not in df.columns.get_level_values(0):
            continue
        # ตลาดไทยกับ US หยุดคนละวัน แถวของวันที่ตลาดนั้นปิดจึงเป็น NaN
        series = df[symbol]["Close"].dropna()
        if not series.empty:
            closes[symbol] = series
    return closes


MARKET_CURRENCY = {"SET": "THB", "US": "USD"}
_ALLOWED_TYPES = {"EQUITY", "ETF"}


def lookup_asset(symbol: str, market: str) -> Asset | None:
    """ตรวจกับ Yahoo ว่ามีหุ้นนี้จริงในตลาดที่ระบุ คืน None ถ้าไม่พบหรือเป็นตลาด/สกุลเงินอื่น

    error จากเครือข่ายจะ raise ออกไป ให้ผู้เรียกตอบว่าตรวจไม่สำเร็จ (ไม่ใช่ "ไม่พบหุ้น")
    """
    info = yf.Ticker(symbol).info or {}
    if info.get("currency") != MARKET_CURRENCY[market]:
        return None
    if info.get("quoteType") not in _ALLOWED_TYPES:
        return None
    name = info.get("longName") or info.get("shortName") or symbol
    return Asset(symbol, name, market, MARKET_CURRENCY[market])


def fetch_daily_ohlc(symbol: str, period: str = "2y") -> pd.DataFrame:
    """ราคาเปิด/สูง/ต่ำ/ปิด รายวันของหุ้น 1 ตัว (คอลัมน์ open, high, low, close) เรียงเก่าไปใหม่

    ไม่มีข้อมูลคืน DataFrame ว่าง
    """
    df = yf.download(
        [symbol],
        period=period,
        interval="1d",
        auto_adjust=False,
        group_by="ticker",
        progress=False,
        threads=False,
    )
    if df.empty or symbol not in df.columns.get_level_values(0):
        return pd.DataFrame(columns=["open", "high", "low", "close"])
    ohlc = df[symbol][["Open", "High", "Low", "Close"]]
    ohlc.columns = ["open", "high", "low", "close"]
    return ohlc.dropna(subset=["close"])
