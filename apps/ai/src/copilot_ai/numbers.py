"""การปัดเศษตัวเลขที่ใช้ร่วมกันทุกโมดูล"""

import math
from decimal import ROUND_HALF_UP, Decimal


def round_half_up(value: float | None, places: int) -> float | None:
    """ปัดครึ่งขึ้น (3.125 -> 3.13) แทน round() ของ Python ที่ปัดแบบ banker's (3.125 -> 3.12)

    ค่า None หรือ NaN คืนเป็น None (ไม่มีข้อมูล ไม่เดา)
    """
    if value is None or math.isnan(value):
        return None
    exp = Decimal(1).scaleb(-places)
    return float(Decimal(str(value)).quantize(exp, rounding=ROUND_HALF_UP))
