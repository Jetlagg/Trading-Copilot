"""Lambda handler: GET /ai/quotes คืนราคาปิดล่าสุดของหุ้นใน watchlist (อ่านจาก DynamoDB)"""

import logging
from dataclasses import asdict
from datetime import UTC, datetime

from copilot_ai import prices, repository
from copilot_ai.handlers.http import json_response
from copilot_ai.quotes import build_quote

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def handler(event, context):
    try:
        assets = repository.list_watchlist()
    except Exception:
        logger.exception("อ่าน watchlist ไม่สำเร็จ")
        return json_response(502, {"error": "อ่านรายชื่อหุ้นไม่สำเร็จ ลองใหม่ภายหลัง"})

    now = datetime.now(UTC)
    quotes = []
    for asset in assets:
        try:
            closes = prices.load_latest(asset, now=now)["close"]
        except Exception:
            # หุ้นตัวหนึ่งอ่านไม่ได้ ไม่ให้ทั้งหน้าพัง แสดงเป็น "ไม่มีข้อมูล"
            logger.exception("อ่านราคาของ %s ไม่สำเร็จ", asset.symbol)
            closes = None
        quotes.append(build_quote(asset, closes))

    missing = [q.symbol for q in quotes if q.close is None]
    if missing:
        logger.warning("ไม่มีข้อมูลราคา: %s", ", ".join(missing))

    return json_response(
        200,
        {
            "source": "yfinance",
            "generated_at": now.isoformat(timespec="seconds"),
            "quotes": [asdict(q) for q in quotes],
        },
    )
