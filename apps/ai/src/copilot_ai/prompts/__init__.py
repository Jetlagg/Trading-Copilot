from pathlib import Path

_DIR = Path(__file__).parent


def load_prompt(name: str) -> str:
    """อ่าน prompt จากไฟล์ .md ในโฟลเดอร์นี้ เช่น load_prompt("analyzer_v1")"""
    return (_DIR / f"{name}.md").read_text(encoding="utf-8")
