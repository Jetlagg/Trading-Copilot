"""เรียก LLM ผ่าน API รูปแบบเดียวกับ OpenAI (/chat/completions)

ผู้ให้บริการส่วนใหญ่ (Gemini, OpenAI, DeepSeek, Mistral, Groq, OpenRouter, Ollama) รับรูปแบบนี้
เพิ่มผู้ให้บริการใหม่ = เพิ่ม base URL ใน PROVIDERS แล้วตั้ง key ตามชื่อใน secrets.py

ชื่อโมเดลเป็น config (env LLM_MODELS) รูปแบบ "<ผู้ให้บริการ>/<โมเดล>" ไม่เขียนตายตัว
ถ้ารุ่นหลักใช้ไม่ได้ (เช่นโดน rate limit) จะลองรุ่นสำรองตามลำดับ
"""

import logging
import os
import re
import time
from dataclasses import dataclass

import requests

from copilot_ai.llm.secrets import api_key

logger = logging.getLogger(__name__)

PROVIDERS = {
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
}

DEFAULT_MODELS = "gemini/gemini-3.5-flash-lite,gemini/gemini-3.1-flash-lite"
TIMEOUT_SECONDS = 12
# เวลารวมทุกรุ่น: API Gateway ตัดที่ 30 วินาที ต้องเหลือเวลาให้ cold start และดึงราคา
TOTAL_BUDGET_SECONDS = 20
# เหลือเวลาน้อยกว่านี้ไม่ลองรุ่นถัดไป เพราะเรียกไม่ทันอยู่ดี
MIN_ATTEMPT_SECONDS = 3
_GOOGLE_KEY_RE = re.compile(r"AIza[0-9A-Za-z_\-]{20,}")


class LlmUnavailableError(RuntimeError):
    """เรียกทุกรุ่นแล้วไม่สำเร็จ"""


@dataclass(frozen=True)
class LlmResult:
    text: str
    model: str


def configured_models() -> list[str]:
    """รุ่นที่จะลองตามลำดับ ตั้งใน env LLM_MODELS คั่นด้วย comma"""
    raw = os.environ.get("LLM_MODELS") or DEFAULT_MODELS
    return [m.strip() for m in raw.split(",") if m.strip()]


def _redact(text: str, secret: str) -> str:
    """ตัด API key ออกจากข้อความ error ก่อน log"""
    if secret:
        text = text.replace(secret, "***")
    return _GOOGLE_KEY_RE.sub("***", text)[:300]


def _call(model: str, system: str, user: str, timeout: float) -> str:
    provider, _, name = model.partition("/")
    base_url = PROVIDERS.get(provider)
    if base_url is None or not name:
        raise ValueError(f"ไม่รู้จักผู้ให้บริการของโมเดล {model}")

    key = api_key(provider)
    try:
        resp = requests.post(
            f"{base_url}/chat/completions",
            # key อยู่ใน header เท่านั้น ไม่ใส่ใน URL (URL มักติดไปกับข้อความ error และ log)
            headers={"Authorization": f"Bearer {key}"},
            # ไม่ส่ง temperature: Gemini 3.x ไม่รับพารามิเตอร์นี้ ใช้ค่าเริ่มต้นของโมเดล
            json={
                "model": name,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            },
            timeout=timeout,
        )
        if not resp.ok:
            raise RuntimeError(f"HTTP {resp.status_code} {_redact(resp.text, key)}")
        return (resp.json()["choices"][0]["message"]["content"] or "").strip()
    except Exception as exc:
        # ข้อความ error ของ requests อาจมี URL/รายละเอียดคำขอ จึงปิด key ก่อนส่งต่อ
        raise RuntimeError(f"{type(exc).__name__}: {_redact(str(exc), key)}") from None


def complete(system: str, user: str) -> LlmResult:
    started = time.monotonic()
    for model in configured_models():
        remaining = TOTAL_BUDGET_SECONDS - (time.monotonic() - started)
        if remaining < MIN_ATTEMPT_SECONDS:
            logger.warning("เวลาไม่พอเรียก %s ข้ามไป", model)
            break
        try:
            text = _call(model, system, user, timeout=min(TIMEOUT_SECONDS, remaining))
        except Exception as exc:
            logger.warning("เรียก %s ไม่สำเร็จ: %s", model, _redact(str(exc), ""))
            continue

        if text:
            return LlmResult(text=text, model=model)
        logger.warning("%s ตอบกลับว่างเปล่า", model)

    raise LlmUnavailableError("เรียก LLM ทุกรุ่นไม่สำเร็จ")
