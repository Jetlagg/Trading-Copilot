"""Lambda handler: GET /ai/quotes คืนราคาปิดล่าสุดของ watchlist เริ่มต้น"""

import json
import logging
from dataclasses import asdict
from datetime import UTC, datetime

from copilot_ai.market_hours import drop_unfinished_bar
from copilot_ai.providers.yfinance_provider import fetch_daily_closes
from copilot_ai.quotes import build_quote
from copilot_ai.watchlist import DEFAULT_WATCHLIST

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def _response(status: int, body: dict) -> dict:
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json; charset=utf-8"},
        "body": json.dumps(body, ensure_ascii=False),
    }


def handler(event, context):
    try:
        closes = fetch_daily_closes(asset.symbol for asset in DEFAULT_WATCHLIST)
    except Exception:
        logger.exception("ดึงราคาจาก yfinance ไม่สำเร็จ")
        return _response(502, {"error": "ดึงข้อมูลราคาไม่สำเร็จ ลองใหม่ภายหลัง"})

    now = datetime.now(UTC)
    quotes = []
    for asset in DEFAULT_WATCHLIST:
        series = closes.get(asset.symbol)
        if series is not None:
            series = drop_unfinished_bar(series, asset.market, now)
        quotes.append(build_quote(asset, series))

    missing = [q.symbol for q in quotes if q.close is None]
    if missing:
        logger.warning("ไม่มีข้อมูลราคา: %s", ", ".join(missing))

    return _response(
        200,
        {
            "source": "yfinance",
            "generated_at": now.isoformat(timespec="seconds"),
            "quotes": [asdict(q) for q in quotes],
        },
    )
