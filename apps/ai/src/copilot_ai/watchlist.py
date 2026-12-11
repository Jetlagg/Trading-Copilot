"""ชนิดข้อมูลสินทรัพย์ และรายชื่อเริ่มต้นที่ใช้ใส่ลง watchlist ครั้งแรก (seed)

watchlist จริงเก็บใน DynamoDB (ดู repository.py) รายชื่อนี้เป็นหุ้นขนาดใหญ่ที่ข้อมูลครบ
เพื่อทดสอบระบบ ไม่ใช่คำแนะนำการลงทุน
"""

import re
from dataclasses import dataclass

# สัญลักษณ์ของ yfinance ที่รับ: ตัวอักษร ตัวเลข - (เช่น BRK-B) และ .BK สำหรับหุ้นไทย
SYMBOL_RE = re.compile(r"[A-Z0-9][A-Z0-9\-]{0,9}(\.BK)?")


@dataclass(frozen=True)
class Asset:
    symbol: str  # สัญลักษณ์ของ yfinance เช่น PTT.BK, AAPL
    name: str
    market: str  # "SET" หรือ "US"
    currency: str  # "THB" หรือ "USD"


DEFAULT_WATCHLIST: tuple[Asset, ...] = (
    Asset("PTT.BK", "PTT", "SET", "THB"),
    Asset("AOT.BK", "Airports of Thailand", "SET", "THB"),
    Asset("CPALL.BK", "CP ALL", "SET", "THB"),
    Asset("KBANK.BK", "Kasikornbank", "SET", "THB"),
    Asset("ADVANC.BK", "Advanced Info Service", "SET", "THB"),
    Asset("AAPL", "Apple", "US", "USD"),
    Asset("MSFT", "Microsoft", "US", "USD"),
    Asset("NVDA", "NVIDIA", "US", "USD"),
    Asset("GOOGL", "Alphabet (Class A)", "US", "USD"),
    Asset("AMZN", "Amazon", "US", "USD"),
)
