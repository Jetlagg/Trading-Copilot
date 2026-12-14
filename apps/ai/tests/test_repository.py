"""ทดสอบ repository กับ DynamoDB จำลอง (Stubber ของ botocore ไม่ต่อ AWS จริง)"""

from datetime import UTC, datetime

import boto3
import pytest
from botocore.stub import ANY, Stubber

from copilot_ai import repository
from copilot_ai.watchlist import Asset

TABLE = "test-table"
PTT = Asset("PTT.BK", "PTT", "SET", "THB")
AAPL = Asset("AAPL", "Apple", "US", "USD")


@pytest.fixture
def stub(monkeypatch):
    client = boto3.client(
        "dynamodb",
        region_name="ap-southeast-2",
        aws_access_key_id="test",
        aws_secret_access_key="test",
    )
    monkeypatch.setattr(repository, "_client", lambda: client)
    monkeypatch.setenv("TABLE_NAME", TABLE)
    with Stubber(client) as stubber:
        yield stubber
        stubber.assert_no_pending_responses()


def _item(asset, added_at):
    return repository._to_item(asset, added_at)


def _query_params():
    return {
        "TableName": TABLE,
        "KeyConditionExpression": "pk = :pk",
        "ExpressionAttributeValues": {":pk": {"S": "WATCHLIST"}},
    }


def test_list_sorted_by_added_time(stub):
    stub.add_response(
        "query",
        {
            "Items": [
                _item(AAPL, "2026-12-02T00:00:00+00:00"),
                _item(PTT, "2026-12-01T00:00:00+00:00"),
            ]
        },
        _query_params(),
    )
    assert repository.list_watchlist() == [PTT, AAPL]


def test_list_follows_pagination(stub):
    page_key = {"pk": {"S": "WATCHLIST"}, "sk": {"S": "PTT.BK"}}
    stub.add_response(
        "query",
        {"Items": [_item(PTT, "2026-12-01T00:00:00+00:00")], "LastEvaluatedKey": page_key},
        _query_params(),
    )
    stub.add_response(
        "query",
        {"Items": [_item(AAPL, "2026-12-02T00:00:00+00:00")]},
        {**_query_params(), "ExclusiveStartKey": page_key},
    )
    assert repository.list_watchlist() == [PTT, AAPL]


def test_get_asset(stub):
    key = {"pk": {"S": "WATCHLIST"}, "sk": {"S": "PTT.BK"}}
    stub.add_response("get_item", {"Item": _item(PTT, "x")}, {"TableName": TABLE, "Key": key})
    stub.add_response("get_item", {}, {"TableName": TABLE, "Key": key})
    assert repository.get_asset("PTT.BK") == PTT
    assert repository.get_asset("PTT.BK") is None


def test_add_puts_item_with_no_overwrite(stub):
    now = datetime(2026, 12, 11, tzinfo=UTC)
    stub.add_response("query", {"Items": []}, _query_params())
    stub.add_response(
        "put_item",
        {},
        {
            "TableName": TABLE,
            "Item": _item(PTT, "2026-12-11T00:00:00+00:00"),
            "ConditionExpression": "attribute_not_exists(sk)",
        },
    )
    repository.add_to_watchlist(PTT, now=now)


def test_add_duplicate_raises(stub):
    stub.add_response("query", {"Items": []}, _query_params())
    stub.add_client_error("put_item", service_error_code="ConditionalCheckFailedException")
    with pytest.raises(repository.AlreadyInWatchlistError):
        repository.add_to_watchlist(PTT)


def test_add_when_full_raises_without_writing(stub):
    items = [
        _item(Asset(f"S{i}", "n", "US", "USD"), f"2026-12-01T00:00:{i:02d}+00:00")
        for i in range(repository.MAX_WATCHLIST)
    ]
    stub.add_response("query", {"Items": items}, _query_params())
    with pytest.raises(repository.WatchlistFullError):
        repository.add_to_watchlist(PTT)


def test_remove(stub):
    params = {
        "TableName": TABLE,
        "Key": {"pk": {"S": "WATCHLIST"}, "sk": {"S": "PTT.BK"}},
        "ReturnValues": "ALL_OLD",
    }
    stub.add_response("delete_item", {"Attributes": _item(PTT, "x")}, params)
    stub.add_response("delete_item", {}, params)
    assert repository.remove_from_watchlist("PTT.BK") is True
    assert repository.remove_from_watchlist("PTT.BK") is False


def test_seed_skips_existing_and_keeps_order(stub):
    now = datetime(2026, 12, 11, tzinfo=UTC)
    stub.add_response(
        "put_item",
        {},
        {
            "TableName": TABLE,
            "Item": _item(PTT, "2026-12-11T00:00:00+00:00"),
            "ConditionExpression": ANY,
        },
    )
    stub.add_client_error("put_item", service_error_code="ConditionalCheckFailedException")
    assert repository.seed_watchlist([PTT, AAPL], now=now) == ["PTT.BK"]


# ---------- แท่งราคา ----------

import pandas as pd  # noqa: E402


def _bar_db_item(date, close, open_=None):
    item = {"pk": {"S": "PRICE#PTT.BK"}, "sk": {"S": date}, "ingested_at": {"S": "x"}}
    item["close"] = {"N": str(close)}
    if open_ is not None:
        item["open"] = {"N": str(open_)}
    return item


def test_put_bars_batches_of_25_and_skips_nan(stub):
    idx = pd.bdate_range("2026-01-05", periods=30)
    df = pd.DataFrame(
        {"open": 1.0, "high": float("nan"), "low": 0.5, "close": 38.200001}, index=idx
    )
    df.iloc[3, df.columns.get_loc("close")] = float("nan")  # แท่งที่ไม่มีราคาปิดต้องไม่ถูกเขียน
    now = datetime(2026, 12, 14, tzinfo=UTC)

    def expected_items(rows):
        return [
            {
                "PutRequest": {
                    "Item": {
                        "pk": {"S": "PRICE#PTT.BK"},
                        "sk": {"S": ts.strftime("%Y-%m-%d")},
                        "ingested_at": {"S": "2026-12-14T00:00:00+00:00"},
                        "open": {"N": "1.0"},
                        "low": {"N": "0.5"},
                        "close": {"N": "38.2"},
                    }
                }
            }
            for ts in rows
        ]

    kept = [ts for i, ts in enumerate(idx) if i != 3]
    stub.add_response("batch_write_item", {}, {"RequestItems": {TABLE: expected_items(kept[:25])}})
    stub.add_response("batch_write_item", {}, {"RequestItems": {TABLE: expected_items(kept[25:])}})
    assert repository.put_bars("PTT.BK", df, now=now) == 29


def test_put_bars_retries_unprocessed(stub, monkeypatch):
    monkeypatch.setattr(repository.time, "sleep", lambda s: None)
    df = pd.DataFrame(
        {"open": [1.0], "high": [1.0], "low": [1.0], "close": [1.0]},
        index=pd.to_datetime(["2026-12-08"]),
    )
    leftover = {TABLE: [{"PutRequest": {"Item": _bar_db_item("2026-12-08", 1.0)}}]}
    stub.add_response("batch_write_item", {"UnprocessedItems": leftover}, {"RequestItems": ANY})
    stub.add_response("batch_write_item", {}, {"RequestItems": leftover})
    assert repository.put_bars("PTT.BK", df) == 1


def test_get_bars_since_and_missing_columns(stub):
    stub.add_response(
        "query",
        {"Items": [_bar_db_item("2026-12-08", 38.4, open_=38.3), _bar_db_item("2026-12-04", 38.2)]},
        {
            "TableName": TABLE,
            "KeyConditionExpression": "pk = :pk AND sk >= :since",
            "ExpressionAttributeValues": {
                ":pk": {"S": "PRICE#PTT.BK"},
                ":since": {"S": "2026-12-01"},
            },
        },
    )
    df = repository.get_bars("PTT.BK", since="2026-12-01")
    assert list(df.columns) == ["open", "high", "low", "close"]
    assert [d.strftime("%Y-%m-%d") for d in df.index] == ["2026-12-04", "2026-12-08"]
    assert df["close"].tolist() == [38.2, 38.4]
    assert pd.isna(df["open"].iloc[0]) and df["open"].iloc[1] == 38.3


def test_latest_bars_and_empty(stub):
    params = {
        "TableName": TABLE,
        "KeyConditionExpression": "pk = :pk",
        "ExpressionAttributeValues": {":pk": {"S": "PRICE#PTT.BK"}},
        "ScanIndexForward": False,
        "Limit": 2,
    }
    stub.add_response(
        "query",
        {"Items": [_bar_db_item("2026-12-08", 38.4), _bar_db_item("2026-12-04", 38.2)]},
        params,
    )
    stub.add_response("query", {"Items": []}, params)
    assert repository.latest_bars("PTT.BK")["close"].tolist() == [38.2, 38.4]
    assert repository.latest_bars("PTT.BK").empty


# ---------- ผลวิเคราะห์ ----------


def test_analysis_roundtrip_with_ttl(stub):
    key = {"pk": {"S": "ANALYSIS#PTT.BK"}, "sk": {"S": "2026-12-14#analyzer_v2"}}
    body = {"symbol": "PTT.BK", "explanation": "คำอธิบาย"}
    now = datetime(2026, 12, 14, tzinfo=UTC)
    stub.add_response(
        "put_item",
        {},
        {
            "TableName": TABLE,
            "Item": {
                **key,
                "body": {"S": '{"symbol": "PTT.BK", "explanation": "คำอธิบาย"}'},
                "expires_at": {"N": str(int(datetime(2027, 3, 14, tzinfo=UTC).timestamp()))},
            },
        },
    )
    stub.add_response(
        "get_item",
        {"Item": {**key, "body": {"S": '{"symbol": "PTT.BK", "explanation": "คำอธิบาย"}'}}},
        {"TableName": TABLE, "Key": key},
    )
    stub.add_response("get_item", {}, {"TableName": TABLE, "Key": key})

    repository.put_analysis("PTT.BK", "2026-12-14", "analyzer_v2", body, now=now)
    assert repository.get_analysis("PTT.BK", "2026-12-14", "analyzer_v2") == body
    assert repository.get_analysis("PTT.BK", "2026-12-14", "analyzer_v2") is None
