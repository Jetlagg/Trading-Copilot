"""คำนวณราคาปิดล่าสุดและการเปลี่ยนแปลงจากราคาปิดก่อนหน้า

ตัวเลขทุกตัวคำนวณที่นี่ AI ไม่คำนวณเอง
"""

from dataclasses import dataclass

import pandas as pd

from copilot_ai.numbers import round_half_up
from copilot_ai.watchlist import Asset


@dataclass(frozen=True)
class Quote:
    symbol: str
    name: str
    market: str
    currency: str
    close: float | None
    prev_close: float | None
    change: float | None  # หน่วยเป็นสกุลเงินของตลาด
    change_pct: float | None  # หน่วยเป็น %
    as_of: str | None  # วันที่ของราคาปิดล่าสุด รูปแบบ YYYY-MM-DD


def build_quote(asset: Asset, closes: pd.Series | None) -> Quote:
    """สร้าง Quote จากราคาปิดรายวันที่เรียงจากเก่าไปใหม่

    ถ้าไม่มีข้อมูล ค่าตัวเลขจะเป็น None (ไม่เดา) และถ้ามีแค่วันเดียวจะไม่มีการเปลี่ยนแปลง
    """
    closes = closes.dropna() if closes is not None else pd.Series(dtype=float)
    if closes.empty:
        return Quote(
            asset.symbol, asset.name, asset.market, asset.currency, None, None, None, None, None
        )

    close = float(closes.iloc[-1])
    as_of = pd.Timestamp(closes.index[-1]).strftime("%Y-%m-%d")

    prev_close = change = change_pct = None
    if len(closes) >= 2:
        prev_close = float(closes.iloc[-2])
        change = close - prev_close
        change_pct = change / prev_close * 100

    return Quote(
        symbol=asset.symbol,
        name=asset.name,
        market=asset.market,
        currency=asset.currency,
        close=round_half_up(close, 4),
        prev_close=round_half_up(prev_close, 4),
        change=round_half_up(change, 4),
        change_pct=round_half_up(change_pct, 2),
        as_of=as_of,
    )
