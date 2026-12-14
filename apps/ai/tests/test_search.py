import json
from types import SimpleNamespace

import pytest

from copilot_ai.handlers import search as search_handler
from copilot_ai.providers import yfinance_provider
from copilot_ai.watchlist import Asset

GULF = Asset("GULF.BK", "Gulf Development", "SET", "THB")


# ---------- search_assets (กรองผลจาก Yahoo) ----------


def _q(symbol, exchange, quote_type="EQUITY", name=None):
    return {"symbol": symbol, "exchange": exchange, "quoteType": quote_type, "longname": name}


@pytest.fixture
def yahoo(monkeypatch):
    responses: dict[str, list[dict]] = {}
    calls: list[str] = []

    def fake_search(q, **kwargs):
        calls.append(q)
        return SimpleNamespace(quotes=responses.get(q, []))

    monkeypatch.setattr(yfinance_provider.yf, "Search", fake_search)
    return responses, calls


def test_filters_markets_types_and_variants(yahoo):
    responses, _ = yahoo
    responses["kasi"] = [
        _q("KBANK.BK", "SET", name="Kasikornbank"),
        _q("BMAS.JK", "JKT"),  # ตลาดอินโดนีเซีย
        _q("KBANK-R.BK", "SET"),  # NVDR ซ้ำกับหุ้นหลัก
        _q("KPCPY", "PNK"),  # OTC
        _q("MFV=F", "CBT", "FUTURE"),
        _q("PTTRX", "NAS", "MUTUALFUND"),
        _q("SPY", "PCX", "ETF", name="SPDR S&P 500"),
    ]
    results = yfinance_provider.search_assets("kasi")
    assert [(a.symbol, a.market, a.currency) for a in results] == [
        ("KBANK.BK", "SET", "THB"),
        ("SPY", "US", "USD"),
    ]
    assert results[0].name == "Kasikornbank"


def test_ticker_like_query_also_searches_bk_and_ranks_exact_first(yahoo):
    responses, calls = yahoo
    responses["gulf"] = [_q("GPOR", "NYQ"), _q("GURE", "NCM")]
    responses["gulf.BK"] = [_q("GULF.BK", "SET")]
    results = yfinance_provider.search_assets("gulf")
    assert calls == ["gulf", "gulf.BK"]
    assert [a.symbol for a in results] == ["GULF.BK", "GPOR", "GURE"]


def test_company_name_query_searches_once_and_limits(yahoo):
    responses, calls = yahoo
    responses["state street"] = [_q(f"S{i}", "NYQ") for i in range(12)]
    results = yfinance_provider.search_assets("state street", limit=8)
    assert calls == ["state street"]
    assert len(results) == 8


# ---------- handler ----------


@pytest.fixture
def env(monkeypatch):
    search_handler._cache.clear()
    calls = []

    def fake_search(query):
        calls.append(query)
        return [GULF]

    monkeypatch.setattr(search_handler, "search_assets", fake_search)
    return calls


def _event(q):
    return {"queryStringParameters": {"q": q}}


def _call(event):
    res = search_handler.handler(event, None)
    return res["statusCode"], json.loads(res["body"])


def test_returns_results_and_caches_normalized_query(env):
    status, body = _call(_event("  Gulf  "))
    assert status == 200
    assert body == {"query": "gulf", "results": [GULF.__dict__]}
    _call(_event("GULF"))
    assert env == ["gulf"]  # คำเดียวกันไม่เรียก Yahoo ซ้ำ


@pytest.mark.parametrize("q", ["", "g", "a" * 31, "ปตท", "<script>", "x/y", "-gulf"])
def test_rejects_invalid_query_without_calling_yahoo(env, q):
    assert _call(_event(q))[0] == 400
    assert env == []


@pytest.mark.parametrize("q", ["AT&T", "brk-b", "ptt.bk", "state street"])
def test_accepts_valid_queries(env, q):
    assert _call(_event(q))[0] == 200


def test_missing_params(env):
    assert search_handler.handler({}, None)["statusCode"] == 400
    assert search_handler.handler(None, None)["statusCode"] == 400


def test_hides_yahoo_error(env, monkeypatch):
    def boom(query):
        raise RuntimeError("yahoo detail")

    monkeypatch.setattr(search_handler, "search_assets", boom)
    status, body = _call(_event("gulf"))
    assert status == 502
    assert "yahoo detail" not in json.dumps(body)
