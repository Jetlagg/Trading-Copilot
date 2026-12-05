from datetime import UTC, datetime

import pandas as pd
import pytest

from copilot_ai.market_hours import drop_unfinished_bar


def _closes(last_date: str):
    return pd.Series([100.0, 101.0], index=pd.to_datetime(["2026-12-02", last_date]))


def _utc(s: str) -> datetime:
    return datetime.fromisoformat(s).replace(tzinfo=UTC)


@pytest.mark.parametrize(
    ("now_utc", "kept"),
    [
        ("2026-12-04 18:00", False),  # 13:00 นิวยอร์ก ตลาดยังเปิด
        ("2026-12-04 21:29", False),  # 16:29 ปิดแล้วแต่ยังอยู่ในเวลาเผื่อ
        ("2026-12-04 21:30", True),  # 16:30 ราคาปิดถือว่านิ่งแล้ว
    ],
)
def test_us_today_bar(now_utc, kept):
    out = drop_unfinished_bar(_closes("2026-12-04"), "US", _utc(now_utc))
    assert (out.index[-1] == pd.Timestamp("2026-12-04")) is kept


@pytest.mark.parametrize(
    ("now_utc", "kept"),
    [
        ("2026-12-04 08:00", False),  # 15:00 กรุงเทพ ตลาดยังเปิด
        ("2026-12-04 10:09", False),  # 17:09 ยังอยู่ในเวลาเผื่อหลัง ATC
        ("2026-12-04 10:10", True),  # 17:10
        ("2026-12-04 18:00", True),  # 01:00 ของวันถัดไปตามเวลาไทย แม้ใน UTC ยังเป็นวันที่ 4
    ],
)
def test_set_today_bar(now_utc, kept):
    out = drop_unfinished_bar(_closes("2026-12-04"), "SET", _utc(now_utc))
    assert (out.index[-1] == pd.Timestamp("2026-12-04")) is kept


def test_keeps_previous_day_bar_while_market_open():
    # 10:00 กรุงเทพวันที่ 4 แต่แท่งล่าสุดเป็นวันที่ 3 ซึ่งปิดไปแล้ว
    out = drop_unfinished_bar(_closes("2026-12-03"), "SET", _utc("2026-12-04 03:00"))
    assert len(out) == 2


def test_empty_series():
    out = drop_unfinished_bar(pd.Series(dtype=float), "US", _utc("2026-12-04 18:00"))
    assert out.empty
