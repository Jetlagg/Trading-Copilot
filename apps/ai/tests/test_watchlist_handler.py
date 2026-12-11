import json

import pytest

from copilot_ai import repository
from copilot_ai.handlers import watchlist as handler_mod
from copilot_ai.watchlist import Asset

GULF = Asset("GULF.BK", "Gulf Development", "SET", "THB")


class FakeRepo:
    def __init__(self, assets=()):
        self.assets = list(assets)

    def list_watchlist(self):
        return list(self.assets)

    def add_to_watchlist(self, asset):
        if any(a.symbol == asset.symbol for a in self.assets):
            raise repository.AlreadyInWatchlistError
        if len(self.assets) >= repository.MAX_WATCHLIST:
            raise repository.WatchlistFullError
        self.assets.append(asset)

    def remove_from_watchlist(self, symbol):
        before = len(self.assets)
        self.assets = [a for a in self.assets if a.symbol != symbol]
        return len(self.assets) < before


@pytest.fixture
def env(monkeypatch):
    repo = FakeRepo()
    for name in ("list_watchlist", "add_to_watchlist", "remove_from_watchlist"):
        monkeypatch.setattr(repository, name, getattr(repo, name))
    lookups = []

    def fake_lookup(symbol, market):
        lookups.append(symbol)
        return GULF if symbol == "GULF.BK" else None

    monkeypatch.setattr(handler_mod, "lookup_asset", fake_lookup)
    return repo, lookups


def _event(method, body=None, symbol=None):
    event = {"requestContext": {"http": {"method": method}}}
    if body is not None:
        event["body"] = json.dumps(body)
    if symbol is not None:
        event["pathParameters"] = {"symbol": symbol}
    return event


def _call(event):
    res = handler_mod.handler(event, None)
    return res["statusCode"], json.loads(res["body"])


@pytest.mark.parametrize(
    ("ticker", "market", "expected"),
    [
        ("ptt", "SET", "PTT.BK"),
        (" PTT.bk ", "SET", "PTT.BK"),
        ("aapl", "US", "AAPL"),
        ("brk-b", "US", "BRK-B"),
        ("BMW.DE", "US", None),
        ("", "SET", None),
        ("PTT", "HK", None),
        ("A" * 11, "US", None),
        ("../x", "US", None),
    ],
)
def test_to_symbol(ticker, market, expected):
    assert handler_mod.to_symbol(ticker, market) == expected


def test_list(env):
    env[0].assets.append(GULF)
    status, body = _call(_event("GET"))
    assert status == 200
    assert body["assets"][0]["symbol"] == "GULF.BK"
    assert body["max"] == repository.MAX_WATCHLIST


def test_add(env):
    status, body = _call(_event("POST", {"ticker": "gulf", "market": "SET"}))
    assert status == 201
    assert body["name"] == "Gulf Development"
    assert env[0].assets == [GULF]


def test_add_invalid_does_not_call_yahoo(env):
    status, _ = _call(_event("POST", {"ticker": "x/y", "market": "SET"}))
    assert status == 400
    assert env[1] == []


@pytest.mark.parametrize("body", [None, "not json", ["list"], {"market": "SET"}])
def test_add_bad_body(env, body):
    event = _event("POST")
    event["body"] = body if isinstance(body, str) or body is None else json.dumps(body)
    assert _call(event)[0] == 400


def test_add_unknown_symbol(env):
    status, body = _call(_event("POST", {"ticker": "NOTREAL", "market": "US"}))
    assert status == 404
    assert "NOTREAL" in body["error"]


def test_add_duplicate(env):
    env[0].assets.append(GULF)
    assert _call(_event("POST", {"ticker": "GULF", "market": "SET"}))[0] == 409


def test_add_when_full(env):
    env[0].assets.extend(Asset(f"S{i}", "n", "US", "USD") for i in range(repository.MAX_WATCHLIST))
    status, body = _call(_event("POST", {"ticker": "GULF", "market": "SET"}))
    assert status == 409
    assert "เต็ม" in body["error"]


def test_add_yahoo_error_is_502(env, monkeypatch):
    def boom(symbol, market):
        raise RuntimeError("network detail")

    monkeypatch.setattr(handler_mod, "lookup_asset", boom)
    status, body = _call(_event("POST", {"ticker": "GULF", "market": "SET"}))
    assert status == 502
    assert "network detail" not in body["error"]


def test_remove(env):
    env[0].assets.append(GULF)
    assert _call(_event("DELETE", symbol="gulf.bk")) == (200, {"removed": "GULF.BK"})
    assert _call(_event("DELETE", symbol="GULF.BK"))[0] == 404
    assert _call(_event("DELETE", symbol="bad/x"))[0] == 400


def test_unknown_method(env):
    assert _call(_event("PUT"))[0] == 405
