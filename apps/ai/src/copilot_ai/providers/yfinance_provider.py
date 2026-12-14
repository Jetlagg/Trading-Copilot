"""ดึงราคาปิดรายวันจาก yfinance

ใช้ auto_adjust=False เพื่อให้ได้ราคาปิดดิบ (ปรับเฉพาะ split) ตรงกับที่ TradingView แสดง
ถ้าใช้ค่าเริ่มต้น (auto_adjust=True) ราคาย้อนหลังจะถูกปรับตามเงินปันผลและไม่ตรงกับกราฟทั่วไป
"""

import os
import re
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


# ตลาดหุ้น US หลักตามรหัสของ Yahoo (ไม่รวม OTC เช่น PNK)
US_EXCHANGES = {"NMS", "NGM", "NCM", "NAS", "NYQ", "ASE", "PCX", "BTS"}
# NVDR (-R) และกระดานต่างชาติ (-F) ราคาเดียวกับหุ้นหลัก แสดงซ้ำจะสับสน
_SET_VARIANT_RE = re.compile(r"-(R|F)\.BK$")


def _market_of(quote: dict) -> str | None:
    symbol = quote.get("symbol") or ""
    if quote.get("quoteType") not in _ALLOWED_TYPES:
        return None
    if symbol.endswith(".BK") and quote.get("exchange") == "SET":
        return None if _SET_VARIANT_RE.search(symbol) else "SET"
    if "." not in symbol and "=" not in symbol and quote.get("exchange") in US_EXCHANGES:
        return "US"
    return None


def search_assets(query: str, limit: int = 8) -> list[Asset]:
    """ค้นหุ้น/ETF ในตลาด SET และ US จากชื่อย่อหรือชื่อบริษัท (ภาษาอังกฤษ)

    Yahoo มักไม่คืนหุ้นไทยเมื่อค้นด้วยชื่อย่อเปล่า ๆ (เช่น "gulf") ถ้าคำค้นดูเป็นชื่อย่อ
    จึงค้น "<คำค้น>.BK" เพิ่มด้วย แล้วเรียงตัวที่ชื่อย่อตรงกับคำค้นขึ้นก่อน
    """
    queries = [query]
    if re.fullmatch(r"[A-Za-z0-9\-]{1,10}", query):
        queries.append(f"{query}.BK")

    found: dict[str, Asset] = {}
    for q in queries:
        for quote in yf.Search(q, max_results=10, news_count=0, lists_count=0).quotes:
            market = _market_of(quote)
            symbol = quote.get("symbol")
            if market and symbol not in found:
                name = quote.get("longname") or quote.get("shortname") or symbol
                found[symbol] = Asset(symbol, name, market, MARKET_CURRENCY[market])

    exact = {query.upper(), f"{query.upper()}.BK"}
    ranked = sorted(found.values(), key=lambda a: a.symbol not in exact)
    return ranked[:limit]
