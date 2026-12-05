"""รายชื่อสินทรัพย์เริ่มต้นของ Sprint 1 (Day 3 จะย้ายไปเก็บใน PostgreSQL)

เลือกหุ้นขนาดใหญ่ที่ข้อมูลครบเพื่อทดสอบระบบ ไม่ใช่คำแนะนำการลงทุน
"""

from dataclasses import dataclass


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
