"""อ่าน/เขียนข้อมูลใน DynamoDB (โค้ดส่วนอื่นเรียกผ่านฟังก์ชันในไฟล์นี้เท่านั้น)

ถ้าวันหน้าย้ายไป SQL แก้แค่ไฟล์นี้ ส่วนอื่นไม่ต้องรู้ว่าข้อมูลเก็บที่ไหน

ใช้ตารางเดียวเก็บข้อมูลหลายชนิด แยกด้วย key 2 ส่วน:
    pk = "WATCHLIST"      sk = "PTT.BK"       หุ้นใน watchlist
    pk = "PRICE#PTT.BK"   sk = "2026-12-08"   แท่งราคารายวัน (open/high/low/close)
    pk = "ANALYSIS#PTT.BK" sk = "2026-12-08#analyzer_v2"  ผลวิเคราะห์ (ลบอัตโนมัติด้วย TTL)

สิทธิ์ใช้ IAM role ของ Lambda (ไม่มีรหัสผ่าน) ชื่อตารางมาจาก env TABLE_NAME
"""

import json
import math
import os
import time
from collections.abc import Iterable
from datetime import UTC, datetime, timedelta
from functools import cache

import pandas as pd

from copilot_ai.numbers import round_half_up
from copilot_ai.watchlist import Asset

WATCHLIST_PK = "WATCHLIST"
MAX_WATCHLIST = 20
OHLC = ("open", "high", "low", "close")
BATCH_SIZE = 25  # ขีดจำกัดของ BatchWriteItem ต่อครั้ง
# ผลวิเคราะห์เก่ากว่านี้ DynamoDB ลบให้เอง (TTL ฟรี) ไม่ต้องเขียนงานลบ
ANALYSIS_TTL = timedelta(days=90)


class WatchlistFullError(Exception):
    pass


class AlreadyInWatchlistError(Exception):
    pass


@cache
def _client():
    import boto3  # มีใน runtime ของ Lambda อยู่แล้ว (ในเครื่องอยู่ในกลุ่ม dev)

    return boto3.client("dynamodb")


def _table() -> str:
    return os.environ["TABLE_NAME"]


def _to_item(asset: Asset, added_at: str) -> dict:
    return {
        "pk": {"S": WATCHLIST_PK},
        "sk": {"S": asset.symbol},
        "name": {"S": asset.name},
        "market": {"S": asset.market},
        "currency": {"S": asset.currency},
        "added_at": {"S": added_at},
    }


def _from_item(item: dict) -> Asset:
    return Asset(
        symbol=item["sk"]["S"],
        name=item["name"]["S"],
        market=item["market"]["S"],
        currency=item["currency"]["S"],
    )


def list_watchlist() -> list[Asset]:
    """หุ้นใน watchlist เรียงตามลำดับที่เพิ่ม (ตัวที่เพิ่มก่อนอยู่ก่อน)"""
    items: list[dict] = []
    kwargs = {
        "TableName": _table(),
        "KeyConditionExpression": "pk = :pk",
        "ExpressionAttributeValues": {":pk": {"S": WATCHLIST_PK}},
    }
    while True:
        resp = _client().query(**kwargs)
        items.extend(resp["Items"])
        if "LastEvaluatedKey" not in resp:
            break
        kwargs["ExclusiveStartKey"] = resp["LastEvaluatedKey"]

    items.sort(key=lambda it: (it["added_at"]["S"], it["sk"]["S"]))
    return [_from_item(it) for it in items]


def get_asset(symbol: str) -> Asset | None:
    resp = _client().get_item(
        TableName=_table(),
        Key={"pk": {"S": WATCHLIST_PK}, "sk": {"S": symbol}},
    )
    item = resp.get("Item")
    return _from_item(item) if item else None


def add_to_watchlist(asset: Asset, *, now: datetime | None = None) -> None:
    """เพิ่มหุ้น ถ้ามีอยู่แล้วหรือ watchlist เต็มจะ raise error"""
    if len(list_watchlist()) >= MAX_WATCHLIST:
        raise WatchlistFullError
    added_at = (now or datetime.now(UTC)).isoformat(timespec="seconds")
    try:
        _client().put_item(
            TableName=_table(),
            Item=_to_item(asset, added_at),
            # เขียนทับไม่ได้ กันการเพิ่มซ้ำแล้วลำดับเปลี่ยน
            ConditionExpression="attribute_not_exists(sk)",
        )
    except _client().exceptions.ConditionalCheckFailedException:
        raise AlreadyInWatchlistError from None


def remove_from_watchlist(symbol: str) -> bool:
    """ลบหุ้น คืน False ถ้าไม่มีอยู่ใน watchlist"""
    resp = _client().delete_item(
        TableName=_table(),
        Key={"pk": {"S": WATCHLIST_PK}, "sk": {"S": symbol}},
        ReturnValues="ALL_OLD",
    )
    return "Attributes" in resp


def seed_watchlist(assets: Iterable[Asset], *, now: datetime | None = None) -> list[str]:
    """ใส่หุ้นเริ่มต้น ข้ามตัวที่มีอยู่แล้ว คืนรายชื่อที่เพิ่มจริง"""
    base = now or datetime.now(UTC)
    added = []
    for i, asset in enumerate(assets):
        # เวลาเพิ่มห่างกันทีละวินาที ให้ลำดับตรงกับรายการเริ่มต้น
        added_at = datetime.fromtimestamp(base.timestamp() + i, UTC).isoformat(timespec="seconds")
        try:
            _client().put_item(
                TableName=_table(),
                Item=_to_item(asset, added_at),
                ConditionExpression="attribute_not_exists(sk)",
            )
            added.append(asset.symbol)
        except _client().exceptions.ConditionalCheckFailedException:
            pass
    return added


# ---------- แท่งราคารายวัน ----------


def _price_pk(symbol: str) -> str:
    return f"PRICE#{symbol}"


def _bar_item(symbol: str, date: str, row: pd.Series, ingested_at: str) -> dict:
    item = {
        "pk": {"S": _price_pk(symbol)},
        "sk": {"S": date},
        "ingested_at": {"S": ingested_at},
    }
    for col in OHLC:
        value = row.get(col)
        # DynamoDB ไม่รับ NaN ข้ามช่องที่ไม่มีค่า (ตอนอ่านจะได้ NaN กลับมา)
        if value is not None and not math.isnan(value):
            item[col] = {"N": str(round_half_up(float(value), 4))}
    return item


def put_bars(symbol: str, ohlc: pd.DataFrame, *, now: datetime | None = None) -> int:
    """เขียนแท่งราคา (เขียนทับวันที่เดิม เพื่ออัปเดตแท่งที่ Yahoo แก้ไขภายหลัง) คืนจำนวนแท่ง"""
    ingested_at = (now or datetime.now(UTC)).isoformat(timespec="seconds")
    ohlc = ohlc.dropna(subset=["close"])
    requests = [
        {
            "PutRequest": {
                "Item": _bar_item(symbol, pd.Timestamp(ts).strftime("%Y-%m-%d"), row, ingested_at)
            }
        }
        for ts, row in ohlc.iterrows()
    ]
    for start in range(0, len(requests), BATCH_SIZE):
        pending = {_table(): requests[start : start + BATCH_SIZE]}
        # DynamoDB อาจตอบกลับบางรายการว่ายังไม่ได้เขียน (UnprocessedItems) ต้องส่งซ้ำ
        for attempt in range(5):
            resp = _client().batch_write_item(RequestItems=pending)
            pending = resp.get("UnprocessedItems") or {}
            if not pending:
                break
            time.sleep(0.2 * 2**attempt)
        else:
            raise RuntimeError(f"เขียนแท่งราคาของ {symbol} ไม่ครบ")
    return len(requests)


def _bars_frame(items: list[dict]) -> pd.DataFrame:
    if not items:
        return pd.DataFrame(columns=list(OHLC), dtype=float)
    rows = {
        pd.Timestamp(it["sk"]["S"]): {
            col: float(it[col]["N"]) if col in it else float("nan") for col in OHLC
        }
        for it in items
    }
    frame = pd.DataFrame.from_dict(rows, orient="index").sort_index()
    return frame[list(OHLC)]


def get_bars(symbol: str, since: str | None = None) -> pd.DataFrame:
    """แท่งราคาเรียงเก่าไปใหม่ (index เป็นวันที่ คอลัมน์ open/high/low/close) ตั้งแต่วันที่ since"""
    kwargs = {
        "TableName": _table(),
        "KeyConditionExpression": "pk = :pk",
        "ExpressionAttributeValues": {":pk": {"S": _price_pk(symbol)}},
    }
    if since:
        kwargs["KeyConditionExpression"] += " AND sk >= :since"
        kwargs["ExpressionAttributeValues"][":since"] = {"S": since}
    items: list[dict] = []
    while True:
        resp = _client().query(**kwargs)
        items.extend(resp["Items"])
        if "LastEvaluatedKey" not in resp:
            break
        kwargs["ExclusiveStartKey"] = resp["LastEvaluatedKey"]
    return _bars_frame(items)


def latest_bars(symbol: str, count: int = 2) -> pd.DataFrame:
    """แท่งล่าสุด count แท่ง เรียงเก่าไปใหม่ (ใช้กับหน้ารายการที่ต้องการแค่ราคาปิดล่าสุด)"""
    resp = _client().query(
        TableName=_table(),
        KeyConditionExpression="pk = :pk",
        ExpressionAttributeValues={":pk": {"S": _price_pk(symbol)}},
        ScanIndexForward=False,
        Limit=count,
    )
    return _bars_frame(resp["Items"])


# ---------- ผลวิเคราะห์ (cache ต่อหุ้น ต่อวันที่ของราคาปิด ต่อเวอร์ชัน prompt) ----------


def _analysis_key(symbol: str, as_of: str, prompt_version: str) -> dict:
    return {"pk": {"S": f"ANALYSIS#{symbol}"}, "sk": {"S": f"{as_of}#{prompt_version}"}}


def get_analysis(symbol: str, as_of: str, prompt_version: str) -> dict | None:
    resp = _client().get_item(TableName=_table(), Key=_analysis_key(symbol, as_of, prompt_version))
    item = resp.get("Item")
    return json.loads(item["body"]["S"]) if item else None


def put_analysis(
    symbol: str, as_of: str, prompt_version: str, body: dict, *, now: datetime | None = None
) -> None:
    now = now or datetime.now(UTC)
    _client().put_item(
        TableName=_table(),
        Item={
            **_analysis_key(symbol, as_of, prompt_version),
            "body": {"S": json.dumps(body, ensure_ascii=False)},
            "expires_at": {"N": str(int((now + ANALYSIS_TTL).timestamp()))},
        },
    )
