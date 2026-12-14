import json

import pandas as pd
import pytest

from copilot_ai import prices, repository
from copilot_ai.handlers import quotes as quotes_handler
from copilot_ai.quotes import build_quote
from copilot_ai.watchlist import DEFAULT_WATCHLIST, Asset

PTT = Asset("PTT.BK", "PTT", "SET", "THB")


def _closes(values, start="2026-12-01"):
    return pd.Series(values, index=pd.date_range(start, periods=len(values), freq="D"))


def test_change_uses_last_two_closes():
    q = build_quote(PTT, _closes([30.0, 32.0, 33.0]))
    assert q.close == 33.0
    assert q.prev_close == 32.0
    assert q.change == 1.0
    assert q.change_pct == pytest.approx(3.13)  # 1 / 32 * 100 = 3.125 -> 3.13
    assert q.as_of == "2026-12-03"


def test_negative_change():
    q = build_quote(PTT, _closes([40.0, 38.0]))
    assert q.change == -2.0
    assert q.change_pct == -5.0


def test_skips_nan_from_market_holiday():
    # วันที่ตลาดไทยหยุดแต่ตลาด US เปิด จะได้ NaN ต้องข้ามไปเทียบกับวันทำการก่อนหน้า
    q = build_quote(PTT, _closes([30.0, float("nan"), 33.0]))
    assert q.prev_close == 30.0
    assert q.change_pct == 10.0


def test_single_day_has_no_change():
    q = build_quote(PTT, _closes([30.0]))
    assert q.close == 30.0
    assert q.prev_close is None
    assert q.change is None
    assert q.change_pct is None


@pytest.mark.parametrize("closes", [None, pd.Series(dtype=float)])
def test_no_data_returns_none_not_guess(closes):
    q = build_quote(PTT, closes)
    assert q.close is None
    assert q.as_of is None
    assert q.market == "SET"
    assert q.currency == "THB"


def test_watchlist_has_five_thai_and_five_us():
    markets = [a.market for a in DEFAULT_WATCHLIST]
    assert markets.count("SET") == 5
    assert markets.count("US") == 5


@pytest.fixture
def watchlist(monkeypatch):
    monkeypatch.setattr(repository, "list_watchlist", lambda: list(DEFAULT_WATCHLIST))


def test_handler_returns_all_assets(monkeypatch, watchlist):
    fake = {"PTT.BK": _closes([30.0, 33.0]).to_frame("close")}
    empty = pd.DataFrame(columns=["close"], dtype=float)
    monkeypatch.setattr(
        prices, "load_latest", lambda asset, now=None: fake.get(asset.symbol, empty)
    )

    res = quotes_handler.handler({}, None)
    body = json.loads(res["body"])

    assert res["statusCode"] == 200
    assert len(body["quotes"]) == len(DEFAULT_WATCHLIST)
    ptt = next(q for q in body["quotes"] if q["symbol"] == "PTT.BK")
    assert ptt["change_pct"] == 10.0
    aapl = next(q for q in body["quotes"] if q["symbol"] == "AAPL")
    assert aapl["close"] is None


def test_handler_symbol_error_shows_missing(monkeypatch, watchlist):
    # หุ้นตัวหนึ่งอ่านไม่ได้ หน้าทั้งหน้ายังแสดงได้ และไม่เปิดเผยรายละเอียด error
    def boom(asset, now=None):
        raise RuntimeError("internal detail")

    monkeypatch.setattr(prices, "load_latest", boom)
    res = quotes_handler.handler({}, None)

    assert res["statusCode"] == 200
    assert all(q["close"] is None for q in json.loads(res["body"])["quotes"])
    assert "internal detail" not in res["body"]


def test_handler_watchlist_error_is_502(monkeypatch):
    def boom():
        raise RuntimeError("dynamodb detail")

    monkeypatch.setattr(repository, "list_watchlist", boom)
    res = quotes_handler.handler({}, None)
    assert res["statusCode"] == 502
    assert "dynamodb detail" not in res["body"]


def test_handler_empty_watchlist(monkeypatch):
    monkeypatch.setattr(repository, "list_watchlist", lambda: [])
    monkeypatch.setattr(prices, "load_latest", lambda asset, now=None: 1 / 0)
    res = quotes_handler.handler({}, None)
    assert res["statusCode"] == 200
    assert json.loads(res["body"])["quotes"] == []
