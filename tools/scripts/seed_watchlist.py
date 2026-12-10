"""ใส่หุ้นเริ่มต้น 10 ตัวลง watchlist ใน DynamoDB (รันครั้งเดียวหลัง deploy ตารางครั้งแรก)

รันจาก apps/ai (ต้อง aws login ก่อน):
    uv run python ../../tools/scripts/seed_watchlist.py

ตัวที่มีอยู่แล้วจะข้าม จึงรันซ้ำได้ไม่เสียหาย และไม่ลบหุ้นที่ผู้ใช้เพิ่มเอง
"""

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "apps" / "ai" / "src"))

from copilot_ai import repository  # noqa: E402
from copilot_ai.watchlist import DEFAULT_WATCHLIST  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--table", default="TradingCopilot")
    parser.add_argument("--region", default="ap-southeast-2")
    args = parser.parse_args()

    os.environ["TABLE_NAME"] = args.table
    os.environ.setdefault("AWS_DEFAULT_REGION", args.region)

    added = repository.seed_watchlist(DEFAULT_WATCHLIST)
    skipped = len(DEFAULT_WATCHLIST) - len(added)
    print(f"เพิ่ม {len(added)} ตัว: {', '.join(added) or '-'}")
    print(f"ข้าม {skipped} ตัว (มีอยู่แล้ว)")
    print(f"watchlist ตอนนี้มี {len(repository.list_watchlist())} ตัว")


if __name__ == "__main__":
    main()
