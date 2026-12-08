"""เรียก LLM ผ่าน LiteLLM

ชื่อโมเดลเป็น config (env) ไม่เขียนตายตัว เปลี่ยนรุ่นได้โดยไม่ต้องแก้โค้ด
ถ้ารุ่นหลักใช้ไม่ได้ (เช่นโดน rate limit) จะลองรุ่นสำรองตามลำดับ
"""

import logging
import os
import re
from dataclasses import dataclass

import litellm

from copilot_ai.llm.secrets import gemini_api_key

# ไม่ส่งข้อมูลการใช้งานออกไป และไม่ให้ LiteLLM log ข้อความที่ส่งหรือได้รับ
litellm.telemetry = False
litellm.turn_off_message_logging = True
# ปิดข้อความ debug ที่ LiteLLM พิมพ์เองตอน error (อาจมี URL ของ request ติดมา)
litellm.suppress_debug_info = True

logger = logging.getLogger(__name__)

DEFAULT_MODELS = "gemini/gemini-3.5-flash-lite,gemini/gemini-3.1-flash-lite"
TIMEOUT_SECONDS = 20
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
    """ตัด API key ออกจากข้อความ error ก่อน log (บางครั้ง URL ของ request ติดมาด้วย)"""
    if secret:
        text = text.replace(secret, "***")
    return _GOOGLE_KEY_RE.sub("***", text)[:300]


def complete(system: str, user: str) -> LlmResult:
    # ไม่ส่ง temperature: Gemini 3.x ไม่รับพารามิเตอร์นี้ ใช้ค่าเริ่มต้นของโมเดล
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]
    api_key = gemini_api_key()
    for model in configured_models():
        try:
            resp = litellm.completion(
                model=model,
                messages=messages,
                api_key=api_key,
                timeout=TIMEOUT_SECONDS,
                # ไม่ใช้ num_retries ของ LiteLLM (ต้องติดตั้ง tenacity เพิ่ม) ใช้การลองรุ่นถัดไปแทน
            )
        except Exception as exc:
            logger.warning(
                "เรียก %s ไม่สำเร็จ: %s %s", model, type(exc).__name__, _redact(str(exc), api_key)
            )
            continue

        text = (resp.choices[0].message.content or "").strip()
        if text:
            return LlmResult(text=text, model=model)
        logger.warning("%s ตอบกลับว่างเปล่า", model)

    raise LlmUnavailableError("เรียก LLM ทุกรุ่นไม่สำเร็จ")
