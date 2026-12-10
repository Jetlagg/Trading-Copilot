"""ตัดแท่งราคาของวันที่ตลาดยังไม่ปิด เพื่อให้แสดงเฉพาะราคาปิดจริง

ระหว่างตลาดเปิด yfinance คืนแท่งของวันนี้เป็นราคาระหว่างวัน ไม่ใช่ราคาปิด
Day 4 จะเพิ่มปฏิทินวันหยุดด้วย exchange_calendars
"""

from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pandas as pd

# เวลาที่ราคาปิดออกแล้ว (เวลาท้องถิ่นของตลาด)
# SET: ช่วงบ่ายจบ 16:30 แล้วต่อด้วยช่วงจับคู่ราคาปิด (ATC) ซึ่งสุ่มจบราว 16:35-16:40
# US: ปิด 16:00 เวลานิวยอร์ก
MARKET_CLOSE: dict[str, tuple[ZoneInfo, time]] = {
    "SET": (ZoneInfo("Asia/Bangkok"), time(16, 40)),
    "US": (ZoneInfo("America/New_York"), time(16, 0)),
}

# เผื่อเวลาให้ผู้ให้บริการข้อมูลอัปเดตราคาปิดสุดท้าย
SETTLE_BUFFER = timedelta(minutes=30)


def drop_unfinished_bar[T: (pd.Series, pd.DataFrame)](
    closes: T, market: str, now: datetime | None = None
) -> T:
    """ถ้าแท่งล่าสุดเป็นของวันที่ยังไม่ถึงเวลาปิด (+ เวลาเผื่อ) ให้ตัดทิ้ง"""
    if closes.empty:
        return closes

    tz, close_time = MARKET_CLOSE[market]
    now_local = (now or datetime.now(UTC)).astimezone(tz)
    last_date = pd.Timestamp(closes.index[-1]).date()
    final_at = datetime.combine(last_date, close_time, tzinfo=tz) + SETTLE_BUFFER

    if now_local < final_at:
        return closes.iloc[:-1]
    return closes
