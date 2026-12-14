import pytest

from copilot_ai.llm.guardrail import check, find_advice, find_leaked_keys, find_unknown_numbers

VALUES = [38.2, 37.1234, -2.4567, 55.0, 200]
AS_OF = "2026-12-04"


@pytest.mark.parametrize(
    "text",
    [
        "ตอนนี้ควรซื้อเพราะ RSI ต่ำ",
        "เป็นจังหวะขายที่ดี",
        "เส้น SMA 50 เป็นแนวรับสำคัญ",
        "คาดว่าราคาจะฟื้นตัว",
        "ราคาน่าจะขึ้นต่อ",
        "This is a good time to BUY.",
    ],
)
def test_detects_advice(text):
    assert find_advice(text)


def test_overbought_is_not_advice():
    # คำว่า overbought / oversold มีคำว่า bought/sold แต่ไม่ใช่ buy/sell
    assert find_advice("RSI อยู่ในโซน overbought ส่วนอีกตัวอยู่ในโซน oversold") == []


def test_numbers_from_data_are_allowed():
    text = "ราคาปิด 38.20 บาท สูงกว่า SMA 20 ที่ 37.12 อยู่ 2.46% ณ วันที่ 4 ธ.ค. 2026 RSI 14 วัน เกิน 70"
    assert find_unknown_numbers(text, VALUES, AS_OF) == []


def test_negative_distance_written_without_sign():
    assert find_unknown_numbers("ต่ำกว่าเส้นอยู่ 2.5%", VALUES, AS_OF) == []


def test_made_up_number_is_rejected():
    assert find_unknown_numbers("ราคาอาจไปถึง 41.50 บาท", VALUES, AS_OF) == ["41.50"]


def test_comma_thousands():
    assert find_unknown_numbers("ราคาปิด 1,234.50", [1234.5], AS_OF) == []


def test_check_combines_reasons():
    result = check("ควรซื้อที่ 41.50", VALUES, AS_OF)
    assert not result.ok
    assert any(r.startswith("advice:") for r in result.reasons)
    assert any(r.startswith("unknown_numbers:") for r in result.reasons)


def test_check_passes_clean_text():
    assert check("ราคาปิด 38.20 อยู่เหนือเส้นค่าเฉลี่ย 20 วัน", VALUES, AS_OF).ok


@pytest.mark.parametrize(
    ("text", "leaked"),
    [
        ("ราคาอยู่ต่ำกว่าเส้น sma_20 อยู่ 6.20%", ["sma_20"]),
        ("ค่า rsi_14 และ distance_from_sma_50_pct", ["distance_from_sma_50_pct", "rsi_14"]),
        ("หุ้น AOT.BK ปิดที่", ["AOT.BK"]),
        ("ณ as_of_th", ["as_of_th"]),
        ("เส้นค่าเฉลี่ย 20 วัน (SMA 20) และ RSI 14 วัน ของ AOT", []),
    ],
)
def test_find_leaked_keys(text, leaked):
    assert find_leaked_keys(text) == leaked


def test_check_blocks_leaked_keys():
    result = check("หุ้น AOT.BK อยู่เหนือ sma_20", [], None)
    assert not result.ok
    assert result.reasons == ["leaked_keys:AOT.BK,sma_20"]
