"""Lambda handler: ดึงแท่งราคารายวันของหุ้นใน watchlist เก็บลง DynamoDB

เรียกโดย EventBridge Scheduler หลังตลาดปิด event = {"market": "SET"} หรือ {"market": "US"}
ไม่ระบุ market (เช่นกด Test ใน Console) = ทุกตลาด ใช้ดึงข้อมูลย้อนหลังครั้งแรก

หุ้นตัวหนึ่งดึงไม่สำเร็จจะทำตัวอื่นต่อ แล้ว raise ตอนท้าย ให้ Lambda นับเป็น error
(สำหรับแจ้งเตือน) โดยข้อมูลของหุ้นที่สำเร็จถูกเก็บไปแล้ว
"""

import logging
from datetime import UTC, datetime

from copilot_ai import prices, repository
from copilot_ai.providers.yfinance_provider import MARKET_CURRENCY

logger = logging.getLogger()
logger.setLevel(logging.INFO)


class IngestError(RuntimeError):
    pass


def handler(event, context):
    market = (event or {}).get("market")
    if market is not None and market not in MARKET_CURRENCY:
        raise ValueError(f"market ต้องเป็น {sorted(MARKET_CURRENCY)} หรือไม่ระบุ")

    now = datetime.now(UTC)
    assets = [a for a in repository.list_watchlist() if market is None or a.market == market]
    written: dict[str, int] = {}
    failed: list[str] = []
    for asset in assets:
        try:
            written[asset.symbol] = prices.refresh(asset, now=now)
        except Exception:
            logger.exception("ดึงข้อมูล %s ไม่สำเร็จ", asset.symbol)
            failed.append(asset.symbol)

    summary = {"market": market or "ALL", "written": written, "failed": failed}
    logger.info("สรุปการดึงข้อมูล: %s", summary)
    if failed:
        raise IngestError(f"ดึงข้อมูลไม่สำเร็จ {len(failed)} ตัว: {', '.join(failed)}")
    return summary
