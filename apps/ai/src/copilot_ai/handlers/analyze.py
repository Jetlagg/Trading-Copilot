"""Lambda handler: GET /ai/analyze?symbol=PTT.BK วิเคราะห์หุ้น 1 ตัวใน watchlist"""

import logging
import time
from dataclasses import asdict
from datetime import UTC, datetime

from copilot_ai import repository
from copilot_ai.analysis import analyze
from copilot_ai.handlers.http import json_response
from copilot_ai.market_hours import drop_unfinished_bar
from copilot_ai.providers.yfinance_provider import fetch_daily_closes
from copilot_ai.watchlist import SYMBOL_RE

logger = logging.getLogger()
logger.setLevel(logging.INFO)

# ย้อนหลัง 2 ปี ให้พอสำหรับ SMA 200 และให้ RSI แบบ Wilder นิ่งพอจะตรงกับ TradingView
HISTORY_PERIOD = "2y"


# เก็บผลไว้ในหน่วยความจำของ Lambda (อยู่ได้ตราบที่ instance ยังไม่ถูกปิด)
# ลดเวลาตอบและประหยัดโควตา LLM เมื่อกดวิเคราะห์หุ้นตัวเดิมซ้ำ
CACHE_TTL_SECONDS = 30 * 60
_cache: dict[str, tuple[float, dict]] = {}


def _cached(symbol: str) -> dict | None:
    hit = _cache.get(symbol)
    if hit and time.monotonic() - hit[0] < CACHE_TTL_SECONDS:
        return hit[1]
    return None


def handler(event, context):
    symbol = ((event or {}).get("queryStringParameters") or {}).get("symbol", "")
    symbol = symbol.strip().upper()
    try:
        asset = repository.get_asset(symbol) if SYMBOL_RE.fullmatch(symbol) else None
    except Exception:
        logger.exception("อ่าน watchlist ไม่สำเร็จ")
        return json_response(502, {"error": "อ่านรายชื่อหุ้นไม่สำเร็จ ลองใหม่ภายหลัง"})
    if asset is None:
        # รับเฉพาะหุ้นใน watchlist กันการยิงสัญลักษณ์อื่นมาเปลืองโควตา
        return json_response(400, {"error": "ไม่รู้จักหุ้นนี้ ใช้ได้เฉพาะหุ้นใน watchlist"})

    if cached := _cached(asset.symbol):
        return json_response(200, cached)

    try:
        closes = fetch_daily_closes([asset.symbol], period=HISTORY_PERIOD).get(asset.symbol)
    except Exception:
        logger.exception("ดึงราคาย้อนหลังของ %s ไม่สำเร็จ", asset.symbol)
        return json_response(502, {"error": "ดึงข้อมูลราคาไม่สำเร็จ ลองใหม่ภายหลัง"})

    now = datetime.now(UTC)
    if closes is not None:
        closes = drop_unfinished_bar(closes, asset.market, now)

    result = analyze(asset, closes) if closes is not None else None
    if result is None:
        return json_response(502, {"error": "ไม่มีข้อมูลราคาเพียงพอสำหรับวิเคราะห์"})

    body = {"generated_at": now.isoformat(timespec="seconds"), **asdict(result)}
    # ไม่ cache กรณี LLM ใช้ไม่ได้ชั่วคราว ให้กดใหม่แล้วลองเรียกอีกครั้งได้
    if result.explanation_status != "unavailable":
        _cache[asset.symbol] = (time.monotonic(), body)
    return json_response(200, body)
