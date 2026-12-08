"""ลองวิเคราะห์หุ้นจริงในเครื่อง (เรียก yfinance และ Gemini จริง ใช้โควตา)

รันจาก apps/ai:
    uv run --env-file ../../.env python ../../tools/scripts/try_analyze.py PTT.BK NVDA \
        --models gemini/gemini-3.5-flash-lite gemini/gemini-3.8-flash

สคริปต์นี้ไม่พิมพ์ API key ออกมา
"""

import argparse
import logging
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "apps" / "ai" / "src"))

from copilot_ai.analysis import analyze  # noqa: E402
from copilot_ai.llm.client import complete  # noqa: E402
from copilot_ai.market_hours import drop_unfinished_bar  # noqa: E402
from copilot_ai.providers.yfinance_provider import fetch_daily_closes  # noqa: E402
from copilot_ai.watchlist import DEFAULT_WATCHLIST  # noqa: E402

ASSETS = {a.symbol: a for a in DEFAULT_WATCHLIST}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("symbols", nargs="+")
    parser.add_argument("--models", nargs="+", default=[None], help="ไม่ใส่ = ใช้ค่าเริ่มต้น")
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING, format="[%(levelname)s] %(message)s")

    now = datetime.now(UTC)
    for symbol in args.symbols:
        asset = ASSETS[symbol]
        closes = drop_unfinished_bar(
            fetch_daily_closes([symbol], period="2y")[symbol], asset.market, now
        )
        for model in args.models:
            if model:
                os.environ["LLM_MODELS"] = model  # ลองทีละรุ่น ไม่ใช้รุ่นสำรอง

            raw: dict[str, str] = {}

            def llm(system, user, raw=raw):
                result = complete(system, user)
                raw["text"] = result.text  # เก็บข้อความดิบไว้ดูกรณีไม่ผ่าน guardrail
                return result

            result = analyze(asset, closes, llm=llm)
            print(f"\n===== {symbol} · {result.model or model} · {result.explanation_status} =====")
            for key, value in result.indicators.items():
                print(f"  {key:<28} {value}")
            print("\n--- คำอธิบาย ---")
            print(result.explanation or f"(ไม่แสดง) ข้อความดิบ:\n{raw.get('text', '-')}")


if __name__ == "__main__":
    main()
