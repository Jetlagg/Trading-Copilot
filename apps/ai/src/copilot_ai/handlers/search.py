"""Lambda handler: GET /ai/search?q=kasi ค้นหุ้น/ETF ในตลาด SET และ US สำหรับเพิ่มใน watchlist

ค้นด้วยชื่อย่อหรือชื่อบริษัทภาษาอังกฤษ (Yahoo ไม่มีชื่อภาษาไทย)
"""

import logging
import re
import time
from dataclasses import asdict

from copilot_ai.handlers.http import json_response
from copilot_ai.providers.yfinance_provider import search_assets

logger = logging.getLogger()
logger.setLevel(logging.INFO)

# คำค้น: ตัวอักษรอังกฤษ ตัวเลข ช่องว่าง และ . - & (เช่น "AT&T", "BRK-B", "ptt.bk")
_QUERY_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9 .&\-]{1,29}")

# ผลค้นของคำเดิมแทบไม่เปลี่ยน เก็บไว้ในหน่วยความจำ ลดการเรียก Yahoo ตอนหลายคนพิมพ์คำเดียวกัน
CACHE_TTL_SECONDS = 60 * 60
CACHE_MAX = 500
_cache: dict[str, tuple[float, list[dict]]] = {}


def _normalize(raw: str) -> str:
    return " ".join(raw.split()).lower()


def handler(event, context):
    raw = ((event or {}).get("queryStringParameters") or {}).get("q", "")
    query = _normalize(raw)
    if not _QUERY_RE.fullmatch(query):
        return json_response(400, {"error": "พิมพ์ชื่อย่อหรือชื่อบริษัทภาษาอังกฤษอย่างน้อย 2 ตัวอักษร"})

    hit = _cache.get(query)
    if hit and time.monotonic() - hit[0] < CACHE_TTL_SECONDS:
        return json_response(200, {"query": query, "results": hit[1]})

    try:
        results = [asdict(a) for a in search_assets(query)]
    except Exception:
        logger.exception("ค้นหา %r กับ Yahoo ไม่สำเร็จ", query)
        return json_response(502, {"error": "ค้นหาไม่สำเร็จ ลองใหม่ภายหลัง"})

    if len(_cache) >= CACHE_MAX:
        _cache.clear()  # ง่ายกว่า LRU และพอสำหรับปริมาณใช้งานของแอปนี้
    _cache[query] = (time.monotonic(), results)
    return json_response(200, {"query": query, "results": results})
