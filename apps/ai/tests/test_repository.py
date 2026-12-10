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
