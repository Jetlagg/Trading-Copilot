"""Lambda handler: GET /ai/quotes คืนราคาปิดล่าสุดของหุ้นใน watchlist"""

import logging
from dataclasses import asdict
from datetime import UTC, datetime

from copilot_ai import repository
from copilot_ai.handlers.http import json_response
from copilot_ai.market_hours import drop_unfinished_bar
from copilot_ai.providers.yfinance_provider import fetch_daily_closes
from copilot_ai.quotes import build_quote

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def handler(event, context):
    try:
        assets = repository.list_watchlist()
    except Exception:
        logger.exception("อ่าน watchlist ไม่สำเร็จ")
        return json_response(502, {"error": "อ่านรายชื่อหุ้นไม่สำเร็จ ลองใหม่ภายหลัง"})

    try:
        closes = fetch_daily_closes(asset.symbol for asset in assets) if assets else {}
    except Exception:
        logger.exception("ดึงราคาจาก yfinance ไม่สำเร็จ")
        return json_response(502, {"error": "ดึงข้อมูลราคาไม่สำเร็จ ลองใหม่ภายหลัง"})

    now = datetime.now(UTC)
    quotes = []
    for asset in assets:
        series = closes.get(asset.symbol)
        if series is not None:
            series = drop_unfinished_bar(series, asset.market, now)
        quotes.append(build_quote(asset, series))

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
