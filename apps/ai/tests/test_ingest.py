import pytest

from copilot_ai import prices, repository
from copilot_ai.handlers import ingest
from copilot_ai.watchlist import Asset

PTT = Asset("PTT.BK", "PTT", "SET", "THB")
AOT = Asset("AOT.BK", "AOT", "SET", "THB")
AAPL = Asset("AAPL", "Apple", "US", "USD")


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setattr(repository, "list_watchlist", lambda: [PTT, AOT, AAPL])
    refreshed = []

    def fake_refresh(asset, now=None):
        refreshed.append(asset.symbol)
        return 5

    monkeypatch.setattr(prices, "refresh", fake_refresh)
    return refreshed


def test_only_requested_market(env):
    result = ingest.handler({"market": "SET"}, None)
    assert env == ["PTT.BK", "AOT.BK"]
    assert result == {"market": "SET", "written": {"PTT.BK": 5, "AOT.BK": 5}, "failed": []}


@pytest.mark.parametrize("event", [{}, None])
def test_no_market_means_all(env, event):
    ingest.handler(event, None)
    assert env == ["PTT.BK", "AOT.BK", "AAPL"]


def test_invalid_market(env):
    with pytest.raises(ValueError):
        ingest.handler({"market": "HK"}, None)
    assert env == []


def test_one_failure_continues_then_raises(env, monkeypatch):
    done = []

    def flaky(asset, now=None):
        if asset.symbol == "PTT.BK":
            raise RuntimeError("yahoo down")
        done.append(asset.symbol)
        return 5

    monkeypatch.setattr(prices, "refresh", flaky)
    with pytest.raises(ingest.IngestError, match="PTT.BK"):
        ingest.handler({"market": "SET"}, None)
    assert done == ["AOT.BK"]  # ตัวอื่นยังถูกเก็บ
