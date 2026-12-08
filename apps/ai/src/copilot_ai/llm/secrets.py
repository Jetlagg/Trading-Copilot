"""อ่าน API key ของ LLM

- ในเครื่อง: อ่านจาก env GEMINI_API_KEY (โหลดจาก .env ด้วย uv run --env-file)
- บน Lambda: อ่านจาก SSM Parameter Store (SecureString) ตามชื่อใน env GEMINI_API_KEY_PARAM

ห้าม log หรือคืนค่า key ออกไปนอกฟังก์ชันนี้ นอกจากส่งให้ LLM client
"""

import os
from functools import cache


class MissingApiKeyError(RuntimeError):
    pass


@cache
def gemini_api_key() -> str:
    key = os.environ.get("GEMINI_API_KEY")
    if key:
        return key

    param = os.environ.get("GEMINI_API_KEY_PARAM")
    if not param:
        raise MissingApiKeyError(
            "ไม่พบ Gemini API key: ตั้ง GEMINI_API_KEY (ในเครื่อง) หรือ GEMINI_API_KEY_PARAM (บน Lambda)"
        )

    import boto3  # โหลดเฉพาะบน Lambda ในเครื่องไม่จำเป็น

    resp = boto3.client("ssm").get_parameter(Name=param, WithDecryption=True)
    return resp["Parameter"]["Value"]
