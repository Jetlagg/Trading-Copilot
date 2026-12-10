import json

import pandas as pd
import pytest

from copilot_ai import analysis, repository
from copilot_ai.handlers import analyze as analyze_handler
from copilot_ai.llm import guardrail
from copilot_ai.llm.client import LlmResult, LlmUnavailableError
from copilot_ai.watchlist import Asset

PTT = Asset("PTT.BK", "PTT", "SET", "THB")


def _closes(n=250, start="2025-01-02"):
    return pd.Series(
        [30.0 + (i % 10) * 0.5 for i in range(n)], index=pd.bdate_range(start, periods=n)
    )


def _llm(text, model="gemini/test"):
    calls = []

    def fake(system, user):
        calls.append((system, user))
        return LlmResult(text=text, model=model)

    fake.calls = calls
    return fake


def test_indicators_sent_to_llm_match_snapshot():
    llm = _llm("ราคาอยู่เหนือเส้นค่าเฉลี่ย 20 วัน")
    result = analysis.analyze(PTT, _closes(), llm=llm)

    system, user = llm.calls[0]
    payload = json.loads(user)
    assert "ห้ามแนะนำให้ซื้อ" in system
    assert payload == result.indicators
    assert set(payload) >= {"close", "sma_20", "sma_50", "sma_200", "rsi_14", "as_of"}
    assert result.explanation_status == "ok"
    assert result.model == "gemini/test"
    assert result.prompt_version == "analyzer_v2"


@pytest.mark.parametrize(
    ("iso", "expected"),
    [("2026-12-04", "4 ธ.ค. 2026"), ("2026-01-15", "15 ม.ค. 2026")],
)
def test_thai_date(iso, expected):
    assert analysis.thai_date(iso) == expected


def test_thai_date_passes_guardrail():
    text = f"ข้อมูล ณ วันที่ {analysis.thai_date('2026-12-04')} ราคาต่ำกว่าเส้น 50 วันอยู่ 4.02%"
    assert guardrail.check(text, [-4.02], "2026-12-04").ok


def test_advice_is_blocked():
    result = analysis.analyze(PTT, _closes(), llm=_llm("ตอนนี้ควรซื้อ"))
    assert result.explanation is None
    assert result.explanation_status == "blocked"


def test_made_up_number_is_blocked():
    result = analysis.analyze(PTT, _closes(), llm=_llm("ราคาอาจขยับไป 99.99"))
    assert result.explanation is None
    assert result.explanation_status == "blocked"


def test_llm_unavailable_still_returns_indicators():
    def down(system, user):
        raise LlmUnavailableError("down")

    result = analysis.analyze(PTT, _closes(), llm=down)
    assert result.explanation is None
    assert result.explanation_status == "unavailable"
    assert result.indicators["close"] is not None


def test_no_data():
    assert analysis.analyze(PTT, pd.Series(dtype=float), llm=_llm("x")) is None


# ---------- handler ----------


@pytest.fixture
def handler_env(monkeypatch):
    analyze_handler._cache.clear()
    monkeypatch.setattr(
        repository, "get_asset", lambda symbol: PTT if symbol == PTT.symbol else None
    )
    fetches = []

    def fake_fetch(symbols, period):
        fetches.append((list(symbols), period))
        return {symbols[0]: _closes()}

    monkeypatch.setattr(analyze_handler, "fetch_daily_closes", fake_fetch)
    llm = _llm("ราคาอยู่เหนือเส้นค่าเฉลี่ย 20 วัน")
    monkeypatch.setattr(
        analyze_handler, "analyze", lambda asset, closes: analysis.analyze(asset, closes, llm=llm)
    )
    return fetches, llm


def _event(symbol):
    return {"queryStringParameters": {"symbol": symbol}}


@pytest.mark.parametrize("event", [{}, None, _event(""), _event("TSLA"), _event("PTT")])
def test_handler_rejects_symbols_outside_watchlist(event, handler_env):
    res = analyze_handler.handler(event, None)
    assert res["statusCode"] == 400
    assert handler_env[0] == []  # ไม่ดึงข้อมูลเลย


def test_handler_returns_analysis(handler_env):
    res = analyze_handler.handler(_event("ptt.bk"), None)
    body = json.loads(res["body"])

    assert res["statusCode"] == 200
    assert body["symbol"] == "PTT.BK"
    assert body["explanation_status"] == "ok"
    assert handler_env[0] == [(["PTT.BK"], "2y")]


def test_handler_caches_result(handler_env):
    fetches, llm = handler_env
    analyze_handler.handler(_event("PTT.BK"), None)
    analyze_handler.handler(_event("PTT.BK"), None)
    assert len(fetches) == 1
    assert len(llm.calls) == 1


def test_handler_hides_fetch_error(monkeypatch, handler_env):
    def boom(symbols, period):
        raise RuntimeError("internal detail")

    monkeypatch.setattr(analyze_handler, "fetch_daily_closes", boom)
    res = analyze_handler.handler(_event("PTT.BK"), None)
    assert res["statusCode"] == 502
    assert "internal detail" not in res["body"]


def test_handler_watchlist_error_is_502(monkeypatch, handler_env):
    def boom(symbol):
        raise RuntimeError("dynamodb detail")

    monkeypatch.setattr(repository, "get_asset", boom)
    res = analyze_handler.handler(_event("PTT.BK"), None)
    assert res["statusCode"] == 502
    assert "dynamodb detail" not in res["body"]
