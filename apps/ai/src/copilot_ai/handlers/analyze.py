"""Lambda handler: GET /ai/analyze?symbol=PTT.BK วิเคราะห์หุ้น 1 ตัวใน watchlist

ผลวิเคราะห์เก็บใน DynamoDB ต่อหุ้น ต่อวันที่ของราคาปิด ต่อเวอร์ชัน prompt
คนแรกของวันที่กดจะเรียก AI คนถัดไปได้ผลเดิมทันที (ประหยัดโควตา และทุกคนเห็นคำอธิบายเดียวกัน)
ราคาปิดวันใหม่หรือเปลี่ยน prompt = key ใหม่ จึงสร้างคำอธิบายใหม่ให้เอง
"""

import logging
from dataclasses import asdict
from datetime import UTC, datetime

from copilot_ai import prices, repository
from copilot_ai.analysis import PROMPT_VERSION, analyze
from copilot_ai.handlers.http import json_response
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
        # รับเฉพาะหุ้นใน watchlist กันการยิงสัญลักษณ์อื่นมาเปลืองโควตา
        return json_response(400, {"error": "ไม่รู้จักหุ้นนี้ ใช้ได้เฉพาะหุ้นใน watchlist"})

    now = datetime.now(UTC)
    try:
        # ย้อนหลังราว 2 ปี ให้พอสำหรับ SMA 200 และให้ RSI แบบ Wilder นิ่งพอจะตรงกับ TradingView
        closes = prices.load_bars(asset, now=now)["close"].dropna()
    except Exception:
        logger.exception("อ่านราคาย้อนหลังของ %s ไม่สำเร็จ", asset.symbol)
        return json_response(502, {"error": "ดึงข้อมูลราคาไม่สำเร็จ ลองใหม่ภายหลัง"})
    if closes.empty:
        return json_response(502, {"error": "ไม่มีข้อมูลราคาเพียงพอสำหรับวิเคราะห์"})

    as_of = closes.index[-1].strftime("%Y-%m-%d")
    try:
        cached = repository.get_analysis(asset.symbol, as_of, PROMPT_VERSION)
    except Exception:
        # อ่าน cache ไม่ได้ก็ยังวิเคราะห์ต่อได้
        logger.exception("อ่านผลวิเคราะห์ที่เก็บไว้ของ %s ไม่สำเร็จ", asset.symbol)
        cached = None
    if cached:
        return json_response(200, cached)

    result = analyze(asset, closes)
    if result is None:
        return json_response(502, {"error": "ไม่มีข้อมูลราคาเพียงพอสำหรับวิเคราะห์"})

    body = {"generated_at": now.isoformat(timespec="seconds"), **asdict(result)}
    # ไม่เก็บกรณี AI ใช้ไม่ได้ชั่วคราว ให้กดใหม่แล้วลองเรียกอีกครั้งได้
    if result.explanation_status != "unavailable":
        try:
            repository.put_analysis(asset.symbol, as_of, PROMPT_VERSION, body, now=now)
        except Exception:
            logger.exception("เก็บผลวิเคราะห์ของ %s ไม่สำเร็จ", asset.symbol)
    return json_response(200, body)
