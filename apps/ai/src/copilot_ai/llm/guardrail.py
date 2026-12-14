"""ตรวจคำตอบของ LLM ก่อนส่งให้ผู้ใช้

1. ไม่มีคำชี้นำซื้อขายหรือทำนายราคา
2. ตัวเลขทุกตัวในคำตอบต้องมาจากข้อมูลที่โค้ดคำนวณให้ (กัน AI แต่งตัวเลข)

ไม่ผ่านข้อใดข้อหนึ่ง = ไม่แสดงคำอธิบายของ AI (หน้าเว็บยังแสดงตารางตัวเลขได้)
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass

from copilot_ai.numbers import round_half_up

ADVICE_PATTERNS = [
    r"ควรซื้อ", r"ควรขาย", r"ควรถือ", r"ควรรอ", r"แนะนำให้ซื้อ", r"แนะนำให้ขาย",
    r"น่าซื้อ", r"น่าขาย", r"น่าลงทุน", r"น่าเข้า", r"จังหวะซื้อ", r"จังหวะขาย",
    r"จุดเข้าซื้อ", r"จุดซื้อ", r"จุดขาย", r"ช้อนซื้อ", r"ทยอยซื้อ", r"ทยอยขาย",
    r"ขายทำกำไร", r"เป้าราคา", r"ราคาเป้าหมาย", r"แนวรับ", r"แนวต้าน",
    r"ราคา(?:น่าจะ|จะ|อาจจะ)(?:ขึ้น|ลง|ปรับ)", r"คาดว่าราคา",
    r"\bbuy\b", r"\bsell\b", r"target price",
]  # fmt: skip
_ADVICE_RE = re.compile("|".join(ADVICE_PATTERNS), re.IGNORECASE)

# ตัวเลขที่พูดถึงได้โดยไม่ต้องอยู่ในข้อมูล: จำนวนวันของ indicator, เกณฑ์ RSI และจำนวนนับเล็ก ๆ
ALLOWED_CONSTANTS = {0, 14, 20, 30, 50, 70, 100, 200, *range(1, 11)}

_NUMBER_RE = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")

# ชื่อช่องข้อมูลที่หลุดมาในข้อความ (เช่น sma_20, as_of_th) และ symbol แบบ yfinance (AOT.BK)
_LEAKED_KEY_RE = re.compile(r"\b[A-Za-z]+(?:_[A-Za-z0-9]+)+\b|\b[A-Z0-9]+\.BK\b")


@dataclass(frozen=True)
class GuardrailResult:
    ok: bool
    reasons: list[str]


def find_advice(text: str) -> list[str]:
    return sorted({m.group(0) for m in _ADVICE_RE.finditer(text)})


def _allowed_numbers(values: Iterable[float], as_of: str | None) -> set[float]:
    allowed = {float(n) for n in ALLOWED_CONSTANTS}
    for value in values:
        value = abs(value)  # AI อาจเขียน "ต่ำกว่า 2.5%" แทน "-2.5%"
        allowed.add(value)
        for places in (2, 1, 0):
            allowed.add(round_half_up(value, places))
    if as_of:
        allowed.update(float(part) for part in as_of.split("-"))
    return allowed


def find_unknown_numbers(text: str, values: Iterable[float], as_of: str | None) -> list[str]:
    allowed = _allowed_numbers(values, as_of)
    unknown = []
    for raw in _NUMBER_RE.findall(text):
        number = float(raw.replace(",", ""))
        if not any(abs(number - a) < 1e-9 for a in allowed):
            unknown.append(raw)
    return unknown


def find_leaked_keys(text: str) -> list[str]:
    return sorted({m.group(0) for m in _LEAKED_KEY_RE.finditer(text)})


def check(text: str, values: Iterable[float], as_of: str | None) -> GuardrailResult:
    reasons = []
    if leaked := find_leaked_keys(text):
        reasons.append("leaked_keys:" + ",".join(leaked))
    if advice := find_advice(text):
        reasons.append("advice:" + ",".join(advice))
    if unknown := find_unknown_numbers(text, values, as_of):
        reasons.append("unknown_numbers:" + ",".join(unknown))
    return GuardrailResult(ok=not reasons, reasons=reasons)
