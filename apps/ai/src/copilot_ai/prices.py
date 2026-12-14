"""แท่งราคารายวัน: อ่านจาก DynamoDB เป็นหลัก ดึงจาก Yahoo เฉพาะตอนจำเป็น

- งานดึงข้อมูลรายวัน (handlers/ingest.py) เรียก refresh() หลังตลาดปิด
- API ที่ผู้ใช้เรียก (quotes/history/analyze) เรียก load_bars() ซึ่งอ่านจากตาราง
  ถ้ายังไม่มีข้อมูล (เช่นหุ้นที่เพิ่งเพิ่ม) จะดึงจาก Yahoo แล้วเก็บลงตารางทันที

ไม่เก็บแท่งของวันที่ตลาดยังไม่ปิด ข้อมูลในตารางจึงเป็นราคาปิดจริงเสมอ
"""

from datetime import UTC, datetime, timedelta

import pandas as pd

from copilot_ai import repository
from copilot_ai.market_hours import drop_unfinished_bar
from copilot_ai.providers.yfinance_provider import fetch_daily_ohlc
from copilot_ai.watchlist import Asset

# ครั้งแรกดึงย้อนหลัง 2 ปี (พอสำหรับ SMA 200 และให้ RSI แบบ Wilder นิ่งเหมือน TradingView)
FULL_PERIOD = "2y"
# รอบถัดไปดึงแค่ 1 เดือนล่าสุดแล้วเขียนทับ เพื่ออัปเดตแท่งที่ Yahoo แก้ไขย้อนหลัง
RECENT_PERIOD = "1mo"
# ช่วงที่อ่านไปคำนวณ indicator (เท่ากับที่ใช้ตอนเทียบกับ TradingView)
LOOKBACK_DAYS = 730


def _fetch_finished(asset: Asset, period: str, now: datetime) -> pd.DataFrame:
    return drop_unfinished_bar(fetch_daily_ohlc(asset.symbol, period=period), asset.market, now)


def refresh(asset: Asset, *, now: datetime | None = None) -> int:
    """ดึงแท่งล่าสุดจาก Yahoo แล้วเก็บลงตาราง คืนจำนวนแท่งที่เขียน"""
    now = now or datetime.now(UTC)
    has_data = not repository.latest_bars(asset.symbol, count=1).empty
    bars = _fetch_finished(asset, RECENT_PERIOD if has_data else FULL_PERIOD, now)
    return repository.put_bars(asset.symbol, bars, now=now) if not bars.empty else 0


def load_bars(asset: Asset, *, now: datetime | None = None) -> pd.DataFrame:
    """แท่งราคาย้อนหลังราว 2 ปีจากตาราง ถ้ายังไม่มีข้อมูลจะดึงจาก Yahoo แล้วเก็บไว้"""
    now = now or datetime.now(UTC)
    since = (now - timedelta(days=LOOKBACK_DAYS)).strftime("%Y-%m-%d")
    bars = repository.get_bars(asset.symbol, since=since)
    if not bars.empty:
        return bars

    bars = _fetch_finished(asset, FULL_PERIOD, now)
    if not bars.empty:
        repository.put_bars(asset.symbol, bars, now=now)
    return bars


def load_latest(asset: Asset, *, now: datetime | None = None) -> pd.DataFrame:
    """2 แท่งล่าสุด (ราคาปิดและวันก่อนหน้า) สำหรับหน้ารายการ"""
    bars = repository.latest_bars(asset.symbol, count=2)
    return bars if not bars.empty else load_bars(asset, now=now).tail(2)
