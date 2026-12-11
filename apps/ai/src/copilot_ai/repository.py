"""อ่าน/เขียนข้อมูลใน DynamoDB (โค้ดส่วนอื่นเรียกผ่านฟังก์ชันในไฟล์นี้เท่านั้น)

ถ้าวันหน้าย้ายไป SQL แก้แค่ไฟล์นี้ ส่วนอื่นไม่ต้องรู้ว่าข้อมูลเก็บที่ไหน

ใช้ตารางเดียวเก็บข้อมูลหลายชนิด แยกด้วย key 2 ส่วน:
    pk = "WATCHLIST"      sk = "PTT.BK"         หุ้นใน watchlist
    (Day 4) pk = "PRICE#PTT.BK"   sk = "2026-12-08"   ราคารายวัน

สิทธิ์ใช้ IAM role ของ Lambda (ไม่มีรหัสผ่าน) ชื่อตารางมาจาก env TABLE_NAME
"""

import os
from collections.abc import Iterable
from datetime import UTC, datetime
from functools import cache

from copilot_ai.watchlist import Asset

WATCHLIST_PK = "WATCHLIST"
MAX_WATCHLIST = 20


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
