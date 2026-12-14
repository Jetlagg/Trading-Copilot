"""วิเคราะห์หุ้น 1 ตัว: โค้ดคำนวณ indicator แล้วให้ LLM อธิบายเป็นภาษาไทย

ตัวเลขทุกตัวมาจาก indicators ส่วน LLM ทำหน้าที่อธิบายเท่านั้น และคำอธิบายต้องผ่าน guardrail
"""

import json
import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

import pandas as pd

from copilot_ai.indicators.technical import TechnicalSnapshot, build_snapshot
from copilot_ai.llm import guardrail
from copilot_ai.llm.client import LlmResult, LlmUnavailableError, complete
from copilot_ai.prompts import load_prompt
from copilot_ai.watchlist import Asset

logger = logging.getLogger(__name__)

PROMPT_VERSION = "analyzer_v3"

ExplanationStatus = Literal["ok", "blocked", "unavailable"]

_THAI_MONTHS = (
    "ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.",
    "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค.",
)  # fmt: skip


def thai_date(iso: str) -> str:
    """'2026-12-04' -> '4 ธ.ค. 2026' (ปี ค.ศ. เหมือนหน้าเว็บ ตัวเลขจึงผ่าน guardrail ได้)"""
    year, month, day = (int(p) for p in iso.split("-"))
    return f"{day} {_THAI_MONTHS[month - 1]} {year}"


@dataclass(frozen=True)
class Analysis:
    symbol: str
    name: str
    market: str
    currency: str
    indicators: dict  # ตัวเลขที่โค้ดคำนวณ (ชุดเดียวกับที่ส่งให้ LLM)
    explanation: str | None  # None ถ้า LLM ใช้ไม่ได้หรือไม่ผ่าน guardrail
    explanation_status: ExplanationStatus
    model: str | None
    prompt_version: str


def build_indicators(asset: Asset, snap: TechnicalSnapshot) -> dict:
    """ข้อมูลที่ส่งให้ LLM และแสดงบนหน้าเว็บ ชื่อ key ตรงกับที่อธิบายไว้ใน prompt"""
    data = {
        "symbol": asset.symbol,
        # ชื่อที่ให้ AI ใช้เรียกหุ้น (ไม่มี .BK ต่อท้าย)
        "ticker": asset.symbol.removesuffix(".BK"),
        "name": asset.name,
        "market": asset.market,
        "currency": asset.currency,
        "as_of": snap.as_of,
        "as_of_th": thai_date(snap.as_of),
        "close": snap.close,
        "rsi_14": snap.rsi,
    }
    for window, value in snap.sma.items():
        data[f"sma_{window}"] = value
    for window, value in snap.distance_pct.items():
        data[f"distance_from_sma_{window}_pct"] = value
    data["bars_used"] = snap.bars
    return data


def _numeric_values(indicators: dict) -> list[float]:
    return [
        v for v in indicators.values() if isinstance(v, int | float) and not isinstance(v, bool)
    ]


def analyze(
    asset: Asset,
    closes: pd.Series,
    *,
    llm: Callable[[str, str], LlmResult] = complete,
) -> Analysis | None:
    snap = build_snapshot(closes)
    if snap is None:
        return None

    indicators = build_indicators(asset, snap)
    explanation = model = None
    status: ExplanationStatus = "unavailable"

    try:
        result = llm(load_prompt(PROMPT_VERSION), json.dumps(indicators, ensure_ascii=False))
    except LlmUnavailableError:
        logger.warning("ไม่มีคำอธิบายจาก LLM สำหรับ %s", asset.symbol)
    else:
        model = result.model
        check = guardrail.check(result.text, _numeric_values(indicators), snap.as_of)
        if check.ok:
            explanation, status = result.text, "ok"
        else:
            status = "blocked"
            logger.warning("คำอธิบายของ %s ไม่ผ่าน guardrail: %s", asset.symbol, check.reasons)

    return Analysis(
        symbol=asset.symbol,
        name=asset.name,
        market=asset.market,
        currency=asset.currency,
        indicators=indicators,
        explanation=explanation,
        explanation_status=status,
        model=model,
        prompt_version=PROMPT_VERSION,
    )
