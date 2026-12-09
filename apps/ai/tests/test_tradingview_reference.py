"""ค่าที่เทียบกับ TradingView ด้วยมือแล้วว่าตรงกัน (กราฟ 1D แท่งวันที่ 4 ธ.ค. 2026)

ราคาปิดในไฟล์ fixture ดึงจาก yfinance (auto_adjust=False) ย้อนหลัง 2 ปี ตัดให้จบที่วันนั้น
ถ้า test นี้ล้มแปลว่าสูตรเปลี่ยนจนไม่ตรงกับ TradingView แล้ว ไม่ใช่ให้แก้ตัวเลขที่คาดไว้
"""

from pathlib import Path

import pandas as pd
import pytest

from copilot_ai.indicators.technical import build_snapshot

FIXTURES = Path(__file__).parent / "fixtures"


def _closes(name: str) -> pd.Series:
    df = pd.read_csv(FIXTURES / name, index_col="date", parse_dates=True)
    return df["close"]


@pytest.mark.parametrize(
    ("fixture", "close", "rsi", "sma"),
    [
        ("PTT.BK_2026-12-04.csv", 38.2, 46.08, {20: 37.8, 50: 39.8, 200: 37.7763}),
        ("NVDA_2026-12-04.csv", 138.81, 34.56, {20: 157.079, 50: 194.7116, 200: 201.7749}),
    ],
)
def test_matches_tradingview(fixture, close, rsi, sma):
    snap = build_snapshot(_closes(fixture))
    assert snap.as_of == "2026-12-04"
    assert snap.close == close
    assert snap.rsi == rsi
    assert snap.sma == sma
