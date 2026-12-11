import json
from pathlib import Path

import pandas as pd
import pytest

from copilot_ai import repository
from copilot_ai.handlers import history as history_handler
from copilot_ai.history import build_history
from copilot_ai.watchlist import Asset

FIXTURES = Path(__file__).parent / "fixtures"
PTT = Asset("PTT.BK", "PTT", "SET", "THB")


def _ohlc_from_fixture(name: str) -> pd.DataFrame:
    closes = pd.read_csv(FIXTURES / name, index_col="date", parse_dates=True)["close"]
    return pd.DataFrame({"open": closes, "high": closes, "low": closes, "close": closes})


@pytest.mark.parametrize(
    ("fixture", "rsi", "sma"),
    [
        ("PTT.BK_2026-12-04.csv", 46.08, {20: 37.8, 50: 39.8, 200: 37.7763}),
        ("NVDA_2026-12-04.csv", 34.56, {20: 157.079, 50: 194.7116, 200: 201.7749}),
    ],
)
def test_last_bar_matches_tradingview(fixture, rsi, sma):
    # จุดสุดท้ายของกราฟต้องตรงกับค่าที่ยืนยันกับ TradingView (ชุดเดียวกับ test_tradingview_reference)
    last = build_history(_ohlc_from_fixture(fixture))[-1]
    assert last["date"] == "2026-12-04"
    assert last["rsi_14"] == rsi
    assert {w: last[f"sma_{w}"] for w in (20, 50, 200)} == sma


def test_shows_only_last_year_with_sma200_from_first_bar():
    bars = build_history(_ohlc_from_fixture("PTT.BK_2026-12-04.csv"))
    assert bars[0]["date"] > "2025-12-04"
    assert bars[0]["sma_200"] is not None  # คำนวณจากข้อมูลก่อนช่วงที่แสดง


def test_short_history_has_none_indicators():
    idx = pd.bdate_range("2026-01-05", periods=5)
    df = pd.DataFrame({"open": 1.0, "high": 2.0, "low": 0.5, "close": 1.5}, index=idx)
    bars = build_history(df)
    assert len(bars) == 5
    assert bars[-1]["sma_20"] is None
    assert bars[-1]["rsi_14"] is None
    assert bars[-1]["high"] == 2.0


def test_empty():
    assert build_history(pd.DataFrame(columns=["open", "high", "low", "close"])) == []


# ---------- handler ----------


@pytest.fixture
def env(monkeypatch):
    history_handler._cache.clear()
    monkeypatch.setattr(repository, "get_asset", lambda s: PTT if s == PTT.symbol else None)
    fetches = []

    def fake_fetch(symbol, period):
        fetches.append(symbol)
        return _ohlc_from_fixture("PTT.BK_2026-12-04.csv")

    monkeypatch.setattr(history_handler, "fetch_daily_ohlc", fake_fetch)
    return fetches


def _event(symbol):
    return {"queryStringParameters": {"symbol": symbol}}


def test_handler_returns_bars_and_caches(env):
    res = history_handler.handler(_event("ptt.bk"), None)
    body = json.loads(res["body"])
    assert res["statusCode"] == 200
    assert body["symbol"] == "PTT.BK"
    assert body["as_of"] == body["bars"][-1]["date"]

    history_handler.handler(_event("PTT.BK"), None)
    assert env == ["PTT.BK"]


@pytest.mark.parametrize("event", [{}, None, _event("TSLA"), _event("bad/x")])
def test_handler_rejects_unknown(env, event):
    assert history_handler.handler(event, None)["statusCode"] == 400
    assert env == []


def test_handler_hides_fetch_error(env, monkeypatch):
    def boom(symbol, period):
        raise RuntimeError("internal detail")

    monkeypatch.setattr(history_handler, "fetch_daily_ohlc", boom)
    res = history_handler.handler(_event("PTT.BK"), None)
    assert res["statusCode"] == 502
    assert "internal detail" not in res["body"]
