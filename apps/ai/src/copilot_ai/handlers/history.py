"""Lambda handler: GET /ai/history?symbol=PTT.BK ข้อมูลกราฟของหุ้น 1 ตัวใน watchlist (อ่านจาก DynamoDB)"""

import logging
from dataclasses import asdict
from datetime import UTC, datetime

from copilot_ai import prices, repository
from copilot_ai.handlers.http import json_response
from copilot_ai.history import build_history
from copilot_ai.watchlist import SYMBOL_RE

logger = logging.getLogger()
logger.setLevel(logging.INFO)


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

    now = datetime.now(UTC)
    try:
        # อ่านราว 2 ปีเพื่อคำนวณ SMA 200 / RSI ให้นิ่ง แล้ว build_history ตัดแสดงแค่ 1 ปีล่าสุด
        ohlc = prices.load_bars(asset, now=now)
    except Exception:
        logger.exception("อ่านราคาย้อนหลังของ %s ไม่สำเร็จ", asset.symbol)
        return json_response(502, {"error": "ดึงข้อมูลราคาไม่สำเร็จ ลองใหม่ภายหลัง"})

    bars = build_history(ohlc)
    if not bars:
        return json_response(502, {"error": "ไม่มีข้อมูลราคาสำหรับวาดกราฟ"})

    body = {
        **asdict(asset),
        "generated_at": now.isoformat(timespec="seconds"),
        "as_of": bars[-1]["date"],
        "bars": bars,
    }
    return json_response(200, body)
