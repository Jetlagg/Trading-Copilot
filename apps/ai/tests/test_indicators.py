import math

import pandas as pd
import pytest

from copilot_ai.indicators.technical import build_snapshot, pct_distance, rsi, sma
from copilot_ai.numbers import round_half_up

# ตัวอย่าง RSI 14 วันของ Wilder จากบทความ RSI ของ StockCharts (ChartSchool)
# ใช้วิธีเดียวกับ ta.rsi ของ TradingView: ค่าแรกเป็นค่าเฉลี่ยธรรมดา แล้วต่อด้วย Wilder smoothing
WILDER_CLOSES = [
    44.3389, 44.0902, 44.1497, 43.6124, 44.2778, 44.8264, 45.0955, 45.4245, 45.8433,
    46.0826, 45.8931, 46.0328, 45.6140, 46.2820, 46.2820, 46.0028, 46.0328, 46.4116,
    46.2222, 45.6439, 46.2122, 46.2521, 45.7137, 46.4515, 45.7835, 45.3548, 44.0288,
    44.1783, 44.2181, 44.5672, 43.4205, 42.6628, 43.1314,
]  # fmt: skip
WILDER_RSI = [
    70.53, 66.32, 66.55, 69.41, 66.36, 57.97, 62.93, 63.26, 56.06, 62.38,
    54.71, 50.42, 39.99, 41.46, 41.87, 45.46, 37.30, 33.08, 37.77,
]  # fmt: skip


def _daily(values: list[float]) -> pd.Series:
    return pd.Series(values, index=pd.bdate_range("2026-01-05", periods=len(values)))


def test_sma_simple_average():
    result = sma(pd.Series([1.0, 2.0, 3.0, 4.0, 5.0]), 3)
    assert result.isna().tolist() == [True, True, False, False, False]
    assert result.iloc[2:].tolist() == [2.0, 3.0, 4.0]


def test_rsi_matches_wilder_reference():
    result = rsi(pd.Series(WILDER_CLOSES))
    assert result.iloc[:14].isna().all()  # ต้องมีการเปลี่ยนแปลงครบ 14 วันก่อน
    assert [round_half_up(v, 2) for v in result.iloc[14:]] == WILDER_RSI


@pytest.mark.parametrize(
    ("closes", "expected"),
    [
        ([float(i) for i in range(1, 30)], 100.0),  # ขึ้นทุกวัน
        ([float(i) for i in range(30, 1, -1)], 0.0),  # ลงทุกวัน
        ([10.0] * 30, 100.0),  # ไม่เปลี่ยนเลย: TradingView ให้ 100 (down == 0)
    ],
)
def test_rsi_edge_cases_follow_tradingview(closes, expected):
    assert rsi(pd.Series(closes)).iloc[-1] == expected


def test_rsi_not_enough_data():
    assert rsi(pd.Series([1.0, 2.0, 3.0])).isna().all()


def test_pct_distance():
    assert pct_distance(110.0, 100.0) == pytest.approx(10.0)
    assert pct_distance(90.0, 100.0) == pytest.approx(-10.0)
    assert pct_distance(100.0, None) is None


def test_snapshot_full_history():
    closes = _daily([100.0 + (i % 7) for i in range(250)])
    snap = build_snapshot(closes)

    assert snap is not None
    assert snap.bars == 250
    assert snap.as_of == closes.index[-1].strftime("%Y-%m-%d")
    assert snap.close == closes.iloc[-1]
    assert set(snap.sma) == {20, 50, 200}
    assert snap.sma[20] == round_half_up(closes.iloc[-20:].mean(), 4)
    assert snap.distance_pct[20] == round_half_up(
        (closes.iloc[-1] - closes.iloc[-20:].mean()) / closes.iloc[-20:].mean() * 100, 2
    )
    assert snap.rsi is not None and 0 <= snap.rsi <= 100


def test_snapshot_short_history_has_no_long_sma():
    snap = build_snapshot(_daily([float(i) for i in range(1, 61)]))  # 60 วัน

    assert snap is not None
    assert snap.sma[50] is not None
    assert snap.sma[200] is None  # ข้อมูลไม่ถึง 200 วัน ไม่เดา
    assert snap.distance_pct[200] is None


def test_snapshot_ignores_missing_days():
    closes = _daily([float(i) for i in range(1, 31)])
    closes.iloc[10] = math.nan
    snap = build_snapshot(closes)
    assert snap is not None and snap.bars == 29


def test_snapshot_empty():
    assert build_snapshot(pd.Series(dtype=float)) is None
