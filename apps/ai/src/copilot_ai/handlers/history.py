"""Lambda handler: GET /ai/history?symbol=PTT.BK ข้อมูลกราฟของหุ้น 1 ตัวใน watchlist"""

import logging
import time
from dataclasses import asdict
from datetime import UTC, datetime

from copilot_ai import repository
from copilot_ai.handlers.http import json_response
from copilot_ai.history import build_history
from copilot_ai.market_hours import drop_unfinished_bar
from copilot_ai.providers.yfinance_provider import fetch_daily_ohlc
from copilot_ai.watchlist import SYMBOL_RE

logger = logging.getLogger()
logger.setLevel(logging.INFO)

# ดึง 2 ปีเพื่อคำนวณ SMA 200 / RSI ให้นิ่ง แล้วแสดงแค่ 1 ปีล่าสุด
FETCH_PERIOD = "2y"

# ข้อมูลรายวันเปลี่ยนวันละครั้ง เก็บไว้ในหน่วยความจำ ลดการเรียก Yahoo
CACHE_TTL_SECONDS = 30 * 60
_cache: dict[str, tuple[float, dict]] = {}


def handler(event, context):
    symbol = ((event or {}).get("queryStringParameters") or {}).get("symbol", "")
    symbol = symbol.strip().upper()
    try:
        asset = repository.get_asset(symbol) if SYMBOL_RE.fullmatch(symbol) else None
    except Exception:
        logger.exception("อ่าน watchlist ไม่สำเร็จ")
        return json_response(502, {"error": "อ่านรายชื่อหุ้นไม่สำเร็จ ลองใหม่ภายหลัง"})
    if asset is None:
        return json_response(400, {"error": "ไม่รู้จักหุ้นนี้ ใช้ได้เฉพาะหุ้นใน watchlist"})

    hit = _cache.get(asset.symbol)
    if hit and time.monotonic() - hit[0] < CACHE_TTL_SECONDS:
        return json_response(200, hit[1])

    try:
        ohlc = fetch_daily_ohlc(asset.symbol, period=FETCH_PERIOD)
    except Exception:
        logger.exception("ดึงราคาย้อนหลังของ %s ไม่สำเร็จ", asset.symbol)
        return json_response(502, {"error": "ดึงข้อมูลราคาไม่สำเร็จ ลองใหม่ภายหลัง"})

    now = datetime.now(UTC)
    bars = build_history(drop_unfinished_bar(ohlc, asset.market, now))
    if not bars:
        return json_response(502, {"error": "ไม่มีข้อมูลราคาสำหรับวาดกราฟ"})

    body = {
        **asdict(asset),
        "generated_at": now.isoformat(timespec="seconds"),
        "as_of": bars[-1]["date"],
        "bars": bars,
    }
    _cache[asset.symbol] = (time.monotonic(), body)
    return json_response(200, body)
