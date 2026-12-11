"""Lambda handler: จัดการ watchlist

    GET    /ai/watchlist            รายชื่อหุ้น
    POST   /ai/watchlist            เพิ่มหุ้น body: {"ticker": "PTT", "market": "SET"}
    DELETE /ai/watchlist/{symbol}   ลบหุ้น เช่น /ai/watchlist/PTT.BK

ยังไม่มีระบบ login (Sprint 2) จึงจำกัดความเสียหายไว้: รับเฉพาะหุ้นที่ Yahoo ยืนยันว่ามีจริง
ในตลาด SET/US, watchlist ไม่เกิน 20 ตัว และ API Gateway จำกัดความถี่ของ route นี้
"""

import base64
import json
import logging
import re
from dataclasses import asdict

from copilot_ai import repository
from copilot_ai.handlers.http import json_response
from copilot_ai.providers.yfinance_provider import MARKET_CURRENCY, lookup_asset
from copilot_ai.watchlist import SYMBOL_RE

logger = logging.getLogger()
logger.setLevel(logging.INFO)

# ชื่อย่อหุ้น: ตัวอักษร ตัวเลข และ - (เช่น BRK-B) ไม่รับ . เพราะเราเติม .BK ให้เอง
_TICKER_RE = re.compile(r"[A-Z0-9][A-Z0-9\-]{0,9}")


def to_symbol(ticker: str, market: str) -> str | None:
    """ "ptt" + SET -> "PTT.BK", "aapl" + US -> "AAPL" คืน None ถ้ารูปแบบไม่ถูกต้อง"""
    ticker = ticker.strip().upper().removesuffix(".BK")
    if market not in MARKET_CURRENCY or not _TICKER_RE.fullmatch(ticker):
        return None
    return f"{ticker}.BK" if market == "SET" else ticker


def _body(event: dict) -> dict:
    raw = event.get("body") or ""
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode("utf-8")
    try:
        data = json.loads(raw)
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _list():
    assets = repository.list_watchlist()
    return json_response(
        200, {"max": repository.MAX_WATCHLIST, "assets": [asdict(a) for a in assets]}
    )


def _add(event: dict):
    body = _body(event)
    ticker, market = body.get("ticker"), body.get("market")
    symbol = to_symbol(ticker, market) if isinstance(ticker, str) else None
    if symbol is None:
        return json_response(400, {"error": "ชื่อย่อหุ้นหรือตลาดไม่ถูกต้อง (ตลาดต้องเป็น SET หรือ US)"})

    try:
        asset = lookup_asset(symbol, market)
    except Exception:
        logger.exception("ตรวจหุ้น %s กับ Yahoo ไม่สำเร็จ", symbol)
        return json_response(502, {"error": "ตรวจสอบหุ้นไม่สำเร็จ ลองใหม่ภายหลัง"})
    if asset is None:
        return json_response(404, {"error": f"ไม่พบหุ้น {symbol} ในตลาด {market}"})

    try:
        repository.add_to_watchlist(asset)
    except repository.AlreadyInWatchlistError:
        return json_response(409, {"error": f"{symbol} อยู่ใน watchlist แล้ว"})
    except repository.WatchlistFullError:
        return json_response(
            409, {"error": f"watchlist เต็มแล้ว (สูงสุด {repository.MAX_WATCHLIST} ตัว)"}
        )
    return json_response(201, asdict(asset))


def _remove(event: dict):
    symbol = ((event.get("pathParameters") or {}).get("symbol") or "").strip().upper()
    if not SYMBOL_RE.fullmatch(symbol):
        return json_response(400, {"error": "ชื่อหุ้นไม่ถูกต้อง"})
    if not repository.remove_from_watchlist(symbol):
        return json_response(404, {"error": f"ไม่มี {symbol} ใน watchlist"})
    return json_response(200, {"removed": symbol})


def handler(event, context):
    event = event or {}
    method = event.get("requestContext", {}).get("http", {}).get("method", "")
    try:
        if method == "GET":
            return _list()
        if method == "POST":
            return _add(event)
        if method == "DELETE":
            return _remove(event)
    except Exception:
        logger.exception("จัดการ watchlist ไม่สำเร็จ")
        return json_response(502, {"error": "ทำรายการไม่สำเร็จ ลองใหม่ภายหลัง"})
    return json_response(405, {"error": "ไม่รองรับคำขอนี้"})
