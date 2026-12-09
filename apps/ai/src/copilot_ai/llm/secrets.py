"""อ่าน API key ของผู้ให้บริการ LLM

ชื่อ env ตามชื่อผู้ให้บริการ เช่น gemini -> GEMINI_API_KEY / GEMINI_API_KEY_PARAM
- ในเครื่อง: อ่านจาก env <PROVIDER>_API_KEY (โหลดจาก .env ด้วย uv run --env-file)
- บน Lambda: อ่านจาก SSM Parameter Store (SecureString) ตามชื่อใน env <PROVIDER>_API_KEY_PARAM

ห้าม log หรือคืนค่า key ออกไปนอกฟังก์ชันนี้ นอกจากส่งให้ LLM client
"""

import os
from functools import cache


class MissingApiKeyError(RuntimeError):
    pass


@cache
def api_key(provider: str) -> str:
    prefix = provider.upper()
    key = os.environ.get(f"{prefix}_API_KEY")
    if key:
        return key

    param = os.environ.get(f"{prefix}_API_KEY_PARAM")
    if not param:
        raise MissingApiKeyError(
            f"ไม่พบ API key ของ {provider}: ตั้ง {prefix}_API_KEY (ในเครื่อง) "
            f"หรือ {prefix}_API_KEY_PARAM (บน Lambda)"
        )

    import boto3  # โหลดเฉพาะบน Lambda ในเครื่องไม่จำเป็น

    resp = boto3.client("ssm").get_parameter(Name=param, WithDecryption=True)
    return resp["Parameter"]["Value"]
