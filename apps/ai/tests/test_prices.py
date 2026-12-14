from datetime import UTC, datetime

import pandas as pd
import pytest

from copilot_ai import prices, repository
from copilot_ai.watchlist import Asset

PTT = Asset("PTT.BK", "PTT", "SET", "THB")
# 14 ธ.ค. 2026 (จันทร์) 20:00 เวลาไทย ตลาดปิดแล้ว แท่งของวันนี้ถือว่าจบแล้ว
NOW = datetime(2026, 12, 14, 13, 0, tzinfo=UTC)


def _ohlc(dates, closes):
    idx = pd.to_datetime(dates)
    return pd.DataFrame({"open": closes, "high": closes, "low": closes, "close": closes}, index=idx)


@pytest.fixture
def db(monkeypatch):
    """ตาราง DynamoDB จำลองในหน่วยความจำ และบันทึกการดึงจาก Yahoo"""
    store: dict[str, pd.DataFrame] = {}
    fetches: list[tuple[str, str]] = []

    def put_bars(symbol, ohlc, now=None):
        old = store.get(symbol)
        merged = ohlc if old is None else pd.concat([old[~old.index.isin(ohlc.index)], ohlc])
        store[symbol] = merged.sort_index()
        return len(ohlc)

    def get_bars(symbol, since=None):
        df = store.get(symbol, _ohlc([], []))
        return df[df.index >= pd.Timestamp(since)] if since else df

    monkeypatch.setattr(repository, "put_bars", put_bars)
    monkeypatch.setattr(repository, "get_bars", get_bars)
    monkeypatch.setattr(repository, "latest_bars", lambda s, count=2: get_bars(s).tail(count))

    yahoo = {"data": _ohlc(["2026-12-10", "2026-12-11", "2026-12-14"], [38.0, 38.2, 38.4])}

    def fake_fetch(symbol, period):
        fetches.append((symbol, period))
        return yahoo["data"]

    monkeypatch.setattr(prices, "fetch_daily_ohlc", fake_fetch)
    return store, fetches, yahoo


def test_refresh_backfills_two_years_first_time(db):
    store, fetches, _ = db
    assert prices.refresh(PTT, now=NOW) == 3
    assert fetches == [("PTT.BK", "2y")]
    assert store["PTT.BK"]["close"].tolist() == [38.0, 38.2, 38.4]


def test_refresh_then_only_recent_and_overwrites(db):
    store, fetches, yahoo = db
    prices.refresh(PTT, now=NOW)
    yahoo["data"] = _ohlc(["2026-12-11", "2026-12-14"], [38.3, 38.5])  # Yahoo แก้ราคาย้อนหลัง
    prices.refresh(PTT, now=NOW)
    assert fetches[-1] == ("PTT.BK", "1mo")
    assert store["PTT.BK"]["close"].tolist() == [38.0, 38.3, 38.5]


def test_refresh_skips_unfinished_bar(db):
    store, _, _ = db
    during_market = datetime(2026, 12, 14, 7, 0, tzinfo=UTC)  # 14:00 เวลาไทย ตลาดยังเปิด
    prices.refresh(PTT, now=during_market)
    assert store["PTT.BK"].index[-1] == pd.Timestamp("2026-12-11")


def test_load_bars_reads_table_without_yahoo(db):
    store, fetches, _ = db
    store["PTT.BK"] = _ohlc(["2024-01-02", "2026-12-11"], [30.0, 38.2])
    bars = prices.load_bars(PTT, now=NOW)
    assert fetches == []
    assert bars.index.tolist() == [pd.Timestamp("2026-12-11")]  # เก่ากว่า 2 ปีไม่ถูกอ่าน


def test_load_bars_fetches_and_stores_when_empty(db):
    store, fetches, _ = db
    bars = prices.load_bars(PTT, now=NOW)
    assert fetches == [("PTT.BK", "2y")]
    assert len(bars) == 3
    assert "PTT.BK" in store


def test_load_latest(db):
    store, fetches, _ = db
    assert prices.load_latest(PTT, now=NOW)["close"].tolist() == [38.2, 38.4]  # ว่าง → ดึงมาเก็บ
    assert prices.load_latest(PTT, now=NOW)["close"].tolist() == [38.2, 38.4]
    assert len(fetches) == 1
